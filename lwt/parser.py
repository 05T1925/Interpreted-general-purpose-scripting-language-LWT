"""Recursive-descent parser for the complete LWT 0.1 grammar."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Callable, NoReturn

from .ast_nodes import (
    ArrayExpression,
    AttemptStatement,
    BreakStatement,
    AssignmentExpression,
    BinaryExpression,
    Block,
    CallExpression,
    ContinueStatement,
    DictEntry,
    DictExpression,
    EachStatement,
    EmitStatement,
    Expression,
    ExpressionStatement,
    FieldExpression,
    FunctionDeclaration,
    ImportDeclaration,
    Identifier,
    IndexExpression,
    LetStatement,
    LiteralExpression,
    ModuleCallExpression,
    Program,
    RecordConstructionExpression,
    RecordDeclaration,
    RecordFieldInitializer,
    ReturnStatement,
    SpawnExpression,
    Statement,
    ThrowStatement,
    TopLevelItem,
    UnaryExpression,
    VariableExpression,
    WhenStatement,
    WhileStatement,
)
from .errors import LwtError, SourceLocation
from .lexer import Token, TokenKind
# S44 P0-4: pre-decode INT literals once during parsing instead of re-parsing
# the lexeme on every evaluation. The chunked converter is shared with runtime.
from ._decimal import parse_decimal_integer


# Each group is left-associative; the groups' order is defined by the call chain.
_EQUALITY_OPERATORS = frozenset({TokenKind.EQUAL_EQUAL, TokenKind.BANG_EQUAL})
_COMPARISON_OPERATORS = frozenset(
    {TokenKind.LESS, TokenKind.LESS_EQUAL, TokenKind.GREATER, TokenKind.GREATER_EQUAL}
)
_ADDITIVE_OPERATORS = frozenset({TokenKind.PLUS, TokenKind.MINUS})
_MULTIPLICATIVE_OPERATORS = frozenset(
    {TokenKind.STAR, TokenKind.SLASH, TokenKind.PERCENT}
)


class Parser:
    """Build an ordered AST or raise one located ``SyntaxError`` diagnostic."""

    def __init__(self, tokens: Sequence[Token], *, module_mode: bool = False) -> None:
        if not tokens or tokens[-1].kind is not TokenKind.EOF:
            raise ValueError("parser input must end with an EOF token")
        self.tokens = tokens
        self.current = 0
        self.module_mode = module_mode

    def parse(self) -> Program:
        items: list[TopLevelItem] = []
        start = _token_location(self._peek())
        imports_open = True
        while not self._check(TokenKind.EOF):
            if self._match(TokenKind.IMPORT):
                if not imports_open:
                    self._error(
                        "import declarations must appear before other top-level items",
                        self._previous(),
                    )
                items.append(self._import_declaration(self._previous()))
            elif self._match(TokenKind.RECORD):
                imports_open = False
                if self.module_mode:
                    self._error("library modules cannot declare record types", self._previous())
                items.append(self._record_declaration(self._previous()))
            elif self._match(TokenKind.FN):
                imports_open = False
                items.append(self._function_declaration(self._previous()))
            else:
                imports_open = False
                if self.module_mode:
                    self._error("library modules may contain only imports and functions", self._peek())
                items.append(self._statement(return_allowed=False, loop_depth=0))
        eof = self._consume(TokenKind.EOF, "expected end of file")
        return Program(tuple(items), start if items else _token_location(eof))

    def _import_declaration(self, keyword: Token) -> ImportDeclaration:
        path = self._consume(TokenKind.STRING, "expected a string path after 'import'")
        self._consume(TokenKind.IDENT, "expected 'as' after import path")
        # `as` is deliberately a contextual word, not a reserved identifier.
        if self._previous().lexeme != "as":
            self._error("expected 'as' after import path", self._previous())
        alias = self._identifier("expected module alias after 'as'")
        self._consume(TokenKind.SEMICOLON, "expected ';' after import declaration")
        return ImportDeclaration(str(path.literal), alias, _token_location(keyword))

    def _record_declaration(self, keyword: Token) -> RecordDeclaration:
        name = self._identifier("expected record name")
        self._consume(TokenKind.LEFT_BRACE, "expected '{' after record name")
        fields: list[Identifier] = []
        seen: set[str] = set()
        if not self._check(TokenKind.RIGHT_BRACE):
            while True:
                field = self._identifier("expected record field name")
                if field.name in seen:
                    self._error("duplicate field name in record declaration", self._previous())
                seen.add(field.name)
                fields.append(field)
                if not self._match(TokenKind.COMMA):
                    break
        self._consume(TokenKind.RIGHT_BRACE, "expected '}' after record fields")
        self._consume(TokenKind.SEMICOLON, "expected ';' after record declaration")
        return RecordDeclaration(name, tuple(fields), _token_location(keyword))

    def _function_declaration(self, keyword: Token) -> FunctionDeclaration:
        name = self._identifier("expected function name")
        self._consume(TokenKind.LEFT_PAREN, "expected '(' after function name")
        parameters: list[Identifier] = []
        seen: set[str] = set()
        if not self._check(TokenKind.RIGHT_PAREN):
            while True:
                parameter = self._identifier("expected parameter name")
                if parameter.name in seen:
                    self._error("duplicate parameter name", self._previous())
                seen.add(parameter.name)
                parameters.append(parameter)
                if not self._match(TokenKind.COMMA):
                    break
        self._consume(TokenKind.RIGHT_PAREN, "expected ')' after parameters")
        body = self._block(return_allowed=True, loop_depth=0)
        return FunctionDeclaration(name, tuple(parameters), body, _token_location(keyword))

    def _statement(self, return_allowed: bool, loop_depth: int) -> Statement:
        if self._match(TokenKind.LET):
            keyword = self._previous()
            name = self._identifier("expected variable name after 'let'")
            self._consume(TokenKind.EQUAL, "expected '=' after variable name")
            initializer = self._expression()
            self._consume(TokenKind.SEMICOLON, "expected ';' after let statement")
            return LetStatement(name, initializer, _token_location(keyword))

        if self._match(TokenKind.RETURN):
            keyword = self._previous()
            if not return_allowed:
                self._error("return is only allowed inside a function", keyword)
            value = None if self._check(TokenKind.SEMICOLON) else self._expression()
            self._consume(TokenKind.SEMICOLON, "expected ';' after return statement")
            return ReturnStatement(value, _token_location(keyword))

        if self._match(TokenKind.ATTEMPT):
            keyword = self._previous()
            body = self._block(return_allowed=return_allowed, loop_depth=loop_depth)
            self._consume(TokenKind.RECOVER, "expected 'recover' after attempt block")
            self._consume(TokenKind.LEFT_PAREN, "expected '(' after 'recover'")
            error_name = self._identifier("expected error variable in recover clause")
            self._consume(TokenKind.RIGHT_PAREN, "expected ')' after recover variable")
            recover_body = self._block(
                return_allowed=return_allowed, loop_depth=loop_depth
            )
            finally_body = None
            if self._match(TokenKind.FINALLY):
                finally_body = self._block(
                    return_allowed=return_allowed, loop_depth=loop_depth
                )
            return AttemptStatement(
                body, error_name, recover_body, _token_location(keyword), finally_body
            )

        if self._match(TokenKind.THROW):
            keyword = self._previous()
            value = self._expression()
            self._consume(TokenKind.SEMICOLON, "expected ';' after throw statement")
            return ThrowStatement(value, _token_location(keyword))

        if self._match(TokenKind.EMIT):
            keyword = self._previous()
            value = self._expression()
            self._consume(TokenKind.SEMICOLON, "expected ';' after emit statement")
            return EmitStatement(value, _token_location(keyword))

        if self._match(TokenKind.WHEN):
            keyword = self._previous()
            self._consume(TokenKind.LEFT_PAREN, "expected '(' after 'when'")
            condition = self._expression()
            self._consume(TokenKind.RIGHT_PAREN, "expected ')' after when condition")
            then_branch = self._block(return_allowed=return_allowed, loop_depth=loop_depth)
            otherwise_branch = None
            if self._match(TokenKind.OTHERWISE):
                otherwise_branch = self._block(return_allowed=return_allowed, loop_depth=loop_depth)
            return WhenStatement(
                condition, then_branch, otherwise_branch, _token_location(keyword)
            )

        if self._match(TokenKind.WHILE):
            keyword = self._previous()
            self._consume(TokenKind.LEFT_PAREN, "expected '(' after 'while'")
            condition = self._expression()
            self._consume(TokenKind.RIGHT_PAREN, "expected ')' after while condition")
            body = self._block(return_allowed=return_allowed, loop_depth=loop_depth + 1)
            return WhileStatement(condition, body, _token_location(keyword))

        if self._match(TokenKind.EACH):
            keyword = self._previous()
            self._consume(TokenKind.LEFT_PAREN, "expected '(' after 'each'")
            variable = self._identifier("expected loop variable after 'each('")
            self._consume(TokenKind.IN, "expected 'in' after each loop variable")
            iterable = self._expression()
            self._consume(TokenKind.RIGHT_PAREN, "expected ')' after each iterable")
            body = self._block(return_allowed=return_allowed, loop_depth=loop_depth + 1)
            return EachStatement(variable, iterable, body, _token_location(keyword))

        if self._match(TokenKind.LEFT_BRACE):
            return self._block(self._previous(), return_allowed, loop_depth)

        if self._match(TokenKind.BREAK):
            keyword = self._previous()
            if loop_depth == 0:
                self._error("'break' is only allowed inside a loop", keyword)
            self._consume(TokenKind.SEMICOLON, "expected ';' after break statement")
            return BreakStatement(_token_location(keyword))

        if self._match(TokenKind.CONTINUE):
            keyword = self._previous()
            if loop_depth == 0:
                self._error("'continue' is only allowed inside a loop", keyword)
            self._consume(TokenKind.SEMICOLON, "expected ';' after continue statement")
            return ContinueStatement(_token_location(keyword))

        expression = self._expression()
        self._consume(TokenKind.SEMICOLON, "expected ';' after expression")
        return ExpressionStatement(expression, expression.location)

    def _block(
        self,
        opening: Token | None = None,
        return_allowed: bool = False,
        loop_depth: int = 0,
    ) -> Block:
        if opening is None:
            opening = self._consume(TokenKind.LEFT_BRACE, "expected '{' to begin block")
        statements: list[Statement] = []
        while not self._check(TokenKind.RIGHT_BRACE) and not self._check(TokenKind.EOF):
            statements.append(self._statement(return_allowed, loop_depth))
        self._consume(TokenKind.RIGHT_BRACE, "expected '}' after block")
        return Block(tuple(statements), _token_location(opening))

    def _expression(self) -> Expression:
        return self._assignment()

    def _assignment(self) -> Expression:
        target = self._logic_or()
        if self._match(TokenKind.EQUAL):
            equals = self._previous()
            if not isinstance(
                target, (VariableExpression, IndexExpression, FieldExpression)
            ):
                self._error("invalid assignment target", equals)
            value = self._assignment()
            return AssignmentExpression(
                target, value, _token_location(equals), target.location
            )
        return target

    def _logic_or(self) -> Expression:
        return self._left_associative(self._logic_and, frozenset({TokenKind.OR}))

    def _logic_and(self) -> Expression:
        return self._left_associative(self._equality, frozenset({TokenKind.AND}))

    def _equality(self) -> Expression:
        return self._left_associative(self._comparison, _EQUALITY_OPERATORS)

    def _comparison(self) -> Expression:
        return self._left_associative(self._additive, _COMPARISON_OPERATORS)

    def _additive(self) -> Expression:
        return self._left_associative(self._multiplicative, _ADDITIVE_OPERATORS)

    def _multiplicative(self) -> Expression:
        return self._left_associative(self._unary, _MULTIPLICATIVE_OPERATORS)

    def _left_associative(
        self,
        next_level: Callable[[], Expression],
        operators: frozenset[TokenKind],
    ) -> Expression:
        expression = next_level()
        while self._peek().kind in operators:
            operator = self._advance()
            right = next_level()
            expression = BinaryExpression(
                expression,
                operator.kind,
                right,
                _token_location(operator),
                expression.location,
            )
        return expression

    def _unary(self) -> Expression:
        if self._match(TokenKind.NOT, TokenKind.MINUS):
            operator = self._previous()
            return UnaryExpression(
                operator.kind, self._unary(), _token_location(operator)
            )
        return self._postfix()

    def _postfix(self) -> Expression:
        expression = self._atom()
        while True:
            if self._match(TokenKind.LEFT_BRACKET):
                access = self._previous()
                index = self._expression()
                self._consume(TokenKind.RIGHT_BRACKET, "expected ']' after index")
                expression = IndexExpression(
                    expression,
                    index,
                    _token_location(access),
                    expression.location,
                )
            elif self._match(TokenKind.DOT):
                access = self._previous()
                field = self._identifier("expected field name after '.'")
                expression = FieldExpression(
                    expression,
                    field,
                    _token_location(access),
                    expression.location,
                )
            else:
                return expression

    def _atom(self) -> Expression:
        if self._match(
            TokenKind.INT,
            TokenKind.STRING,
            TokenKind.TRUE,
            TokenKind.FALSE,
            TokenKind.NULL,
        ):
            token = self._previous()
            # S44 P0-4: INT lexemes keep their spelling for diagnostics and the
            # static checker, but the decoded integer is cached in `value` so
            # the runtime no longer re-parses the same digits on each eval.
            literal = token.literal
            if token.kind is TokenKind.INT:
                literal = parse_decimal_integer(token.lexeme)
            return LiteralExpression(
                token.kind, literal, token.lexeme, _token_location(token)
            )

        if self._match(TokenKind.LEFT_BRACKET):
            opening = self._previous()
            elements: list[Expression] = []
            if not self._check(TokenKind.RIGHT_BRACKET):
                while True:
                    elements.append(self._expression())
                    if not self._match(TokenKind.COMMA):
                        break
            self._consume(TokenKind.RIGHT_BRACKET, "expected ']' after array elements")
            return ArrayExpression(tuple(elements), _token_location(opening))

        if self._match(TokenKind.DICT):
            opening = self._previous()
            self._consume(
                TokenKind.LEFT_BRACE, "expected '{' after 'dict'"
            )
            entries: list[DictEntry] = []
            if not self._check(TokenKind.RIGHT_BRACE):
                while True:
                    key = self._expression()
                    self._consume(TokenKind.COLON, "expected ':' after dict key")
                    value = self._expression()
                    entries.append(DictEntry(key, value, key.location))
                    if not self._match(TokenKind.COMMA):
                        break
            self._consume(TokenKind.RIGHT_BRACE, "expected '}' after dict entries")
            return DictExpression(tuple(entries), _token_location(opening))

        if self._match(TokenKind.SPAWN):
            keyword = self._previous()
            alias: Identifier | None = None
            name_token = self._consume(
                TokenKind.IDENT, "expected a function name after 'spawn'"
            )
            name = self._identifier_from_token(name_token)
            # `spawn m.f(...)`: DOT + IDENT indicates a module-qualified target.
            if self._match(TokenKind.DOT):
                alias = name
                member_token = self._consume(
                    TokenKind.IDENT, "expected a function name after module alias"
                )
                name = self._identifier_from_token(member_token)
            # Parentheses are mandatory: `spawn f;` is a syntax error.
            self._consume(
                TokenKind.LEFT_PAREN, "expected '(' after spawn target"
            )
            arguments: list[Expression] = []
            if not self._check(TokenKind.RIGHT_PAREN):
                while True:
                    arguments.append(self._expression())
                    if not self._match(TokenKind.COMMA):
                        break
            self._consume(TokenKind.RIGHT_PAREN, "expected ')' after spawn arguments")
            return SpawnExpression(
                name, alias, tuple(arguments), _token_location(keyword)
            )

        if self._match(TokenKind.IDENT):
            name_token = self._previous()
            name = self._identifier_from_token(name_token)
            if self._match(TokenKind.LEFT_PAREN):
                arguments: list[Expression] = []
                if not self._check(TokenKind.RIGHT_PAREN):
                    while True:
                        arguments.append(self._expression())
                        if not self._match(TokenKind.COMMA):
                            break
                self._consume(TokenKind.RIGHT_PAREN, "expected ')' after arguments")
                return CallExpression(name, tuple(arguments), name.location)
            if (
                self._check(TokenKind.DOT)
                and self.current + 2 < len(self.tokens)
                and self.tokens[self.current + 2].kind is TokenKind.LEFT_PAREN
            ):
                self._advance()  # dot
                member_token = self._consume(
                    TokenKind.IDENT, "expected function name after module alias"
                )
                member = self._identifier_from_token(member_token)
                self._consume(TokenKind.LEFT_PAREN, "module members can only be called")
                arguments: list[Expression] = []
                if not self._check(TokenKind.RIGHT_PAREN):
                    while True:
                        arguments.append(self._expression())
                        if not self._match(TokenKind.COMMA):
                            break
                self._consume(
                    TokenKind.RIGHT_PAREN, "expected ')' after module call arguments"
                )
                return ModuleCallExpression(name, member, tuple(arguments), name.location)
            if self._match(TokenKind.LEFT_BRACE):
                fields: list[RecordFieldInitializer] = []
                if not self._check(TokenKind.RIGHT_BRACE):
                    while True:
                        field_token = self._consume(
                            TokenKind.IDENT, "expected field name in record constructor"
                        )
                        field = self._identifier_from_token(field_token)
                        self._consume(TokenKind.COLON, "expected ':' after field name")
                        value = self._expression()
                        fields.append(
                            RecordFieldInitializer(field, value, field.location)
                        )
                        if not self._match(TokenKind.COMMA):
                            break
                self._consume(
                    TokenKind.RIGHT_BRACE,
                    "expected '}' after record constructor fields",
                )
                return RecordConstructionExpression(name, tuple(fields), name.location)
            return VariableExpression(name, name.location)

        if self._match(TokenKind.LEFT_PAREN):
            expression = self._expression()
            self._consume(TokenKind.RIGHT_PAREN, "expected ')' after expression")
            return expression

        self._error("expected expression", self._peek())

    def _identifier(self, message: str) -> Identifier:
        return self._identifier_from_token(self._consume(TokenKind.IDENT, message))

    @staticmethod
    def _identifier_from_token(token: Token) -> Identifier:
        return Identifier(token.lexeme, _token_location(token))

    def _consume(self, kind: TokenKind, message: str) -> Token:
        if self._check(kind):
            return self._advance()
        self._error(message, self._peek())

    def _match(self, *kinds: TokenKind) -> bool:
        if any(self._check(kind) for kind in kinds):
            self._advance()
            return True
        return False

    def _check(self, kind: TokenKind) -> bool:
        return self._peek().kind is kind

    def _advance(self) -> Token:
        token = self._peek()
        if token.kind is not TokenKind.EOF:
            self.current += 1
        return token

    def _peek(self) -> Token:
        return self.tokens[self.current]

    def _previous(self) -> Token:
        return self.tokens[self.current - 1]

    @staticmethod
    def _error(message: str, token: Token) -> NoReturn:
        raise LwtError(
            "SyntaxError",
            message,
            2,
            SourceLocation(token.line, token.column, token.source_path),
        )


def parse(tokens: Sequence[Token], *, module_mode: bool = False) -> Program:
    """Parse a complete lexer token stream, including its terminal EOF.

    The parser is recursive descent, so deeply nested source (about 58
    parenthesised levels with CPython's default recursion limit) exhausts the
    host stack. Spec section 7 forbids a Python traceback and fixes no
    language-level depth, so the host limit becomes a located SyntaxError at
    the token being read when it was hit (S58).
    """

    parser = Parser(tokens, module_mode=module_mode)
    try:
        return parser.parse()
    except RecursionError:
        token = _outermost_open_bracket(parser.tokens, parser.current)
        raise LwtError(
            "SyntaxError",
            "source nesting too deep for this interpreter",
            2,
            SourceLocation(token.line, token.column, token.source_path),
        ) from None


_OPENERS = {TokenKind.LEFT_PAREN, TokenKind.LEFT_BRACKET, TokenKind.LEFT_BRACE}
_CLOSERS = {TokenKind.RIGHT_PAREN, TokenKind.RIGHT_BRACKET, TokenKind.RIGHT_BRACE}


def _outermost_open_bracket(tokens: Sequence[Token], reached: int) -> Token:
    """The bracket that opens the nesting the parser was inside when it ran out
    of host stack.

    The token being read at that moment depends on the CPython version's frame
    cost (3.10 and 3.13 differ by one level), so it is not a stable location.
    The outermost bracket still open at that point is: it depends only on the
    source. Falls back to the token being read if none is open.
    """

    reached = min(reached, len(tokens) - 1)
    stack: list[Token] = []
    for token in tokens[: reached + 1]:
        if token.kind in _OPENERS:
            stack.append(token)
        elif token.kind in _CLOSERS and stack:
            stack.pop()
    if stack:
        return stack[0]
    # No bracket open: a long run of prefix operators (`- - - 1`, `not not`).
    # Report where that run starts, which is also version-independent.
    start = reached
    while start > 0 and tokens[start - 1].kind in _PREFIX_OPERATORS:
        start -= 1
    return tokens[start]


_PREFIX_OPERATORS = {TokenKind.MINUS, TokenKind.NOT}


def _token_location(token: Token) -> SourceLocation:
    return SourceLocation(token.line, token.column, token.source_path)
