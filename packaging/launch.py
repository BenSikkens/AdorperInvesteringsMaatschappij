"""Entry script for the PyInstaller build (the frozen app starts here)."""

import sys

from aexapp.app import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
