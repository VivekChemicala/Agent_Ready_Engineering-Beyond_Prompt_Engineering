"""Allow `python -m ops_agent` execution."""

from ops_agent.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
