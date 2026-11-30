"""Run the LWT command line interface with ``python -m lwt``."""

from .cli import console_main


if __name__ == "__main__":
    raise SystemExit(console_main())
