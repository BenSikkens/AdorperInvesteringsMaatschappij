"""Show your own indicators: scripts that are read, and scripts that are refused.

Run from the project root::

    python scripts/examples/custom_indicator_demo.py

It works offline and touches none of your files.
"""

from __future__ import annotations

import sys

from aexapp.script_parser import check

GOOD = 'fast = ema(close, 12)\nslow = ema(close, 26)\npanel(fast - slow, "Fast minus slow")\n'
BAD = (
    'import os\npanel(close)',
    'x = open("secret.txt")\npanel(x)',
    'panel(close.__class__)',
    'n = 20\npanel(sma(clsoe, n))',
)


def main() -> int:
    """Read a good script and some bad ones.

    :returns: 0.
    """
    print(GOOD)
    print("  ->", check(GOOD) or "a correct script")
    for script in BAD:
        print()
        print(script)
        print("  ->", check(script))
    return 0


if __name__ == "__main__":
    sys.exit(main())
