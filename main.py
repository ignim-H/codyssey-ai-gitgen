"""`python main.py commit` / `python main.py pr` 로도 실행할 수 있게 한 진입점."""

import sys

from gitgen.cli import main

if __name__ == "__main__":
    sys.exit(main())
