# S46 bounded schedule exploration

- Generated: `2026-11-19T09:51:55Z`
- Tool: `tools/model_check_concurrency.py`
- Mutant: `none`
- Budget: max_runs=3000 per program, max_decisions=60, time_budget=240.0s total

> This is bounded systematic exploration, **not** a formal proof. `BUDGET_EXHAUSTED` is not `PASS`.

| program | status | runs | outcomes | violations | min prefix | replay |
|---|---|---:|---:|---:|---|---|
| gold-barrier-bfs-greedy-4t | COMPLETE | 485 | 1 | 0 | - | ok |

- Programs: 1
- Runs: 485
- Violations: 0
- Budget exhausted: 0
- Invalid prefixes (skipped): 0
- Thread leaks: 0
- Replay failures: 0

## Outcome classes

### gold-barrier-bfs-greedy-4t
- exit=0 stdout=`GOLD|1|barrier|9|5|2|4|1\nROW|#########\nROW|#A.$$$.B#\nROW|#.#.$.#.#\nROW|#C.$.$.D#\nROW|#########\nBOT|0|A|bfs|10\nBOT|1|B|greedy|16\nTICK|0|-|10,16|0,0|0,0|12,13,14,22,30,32|-|-\nTICK|1|R,L|11,15|0,0|0,0|12,13,14,22,30,32|-|-\nTICK|2|R,L|12,14|1,1|0,0|13,22,30,32|pick:0,pick:1|-\nTICK|3|R,L|12,14|1,1|0,0|13,22,30,32|block:0,block:1|-\nTICK|4|D,S|21,14|1,1|0,0|13,22,30,31,32|gold:31|-\nEND|ticks|4|0,0|0,1\nTASKS|4,4\n` count=485 first_prefix=[]
