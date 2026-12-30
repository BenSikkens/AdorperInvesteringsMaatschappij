"""Show your own indicators: scripts that are read and refused, and their values.

Run from the project root::

    python scripts/examples/custom_indicator_demo.py

It works offline and touches none of your files.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from aexapp.script_interpreter import PriceData, run
from aexapp.script_parser import check

SPECIFICATION = Path(__file__).resolve().parents[2] / "docs" / "en" / "indicator-language.md"


def made_up_prices() -> PriceData:
    """Make a year of prices that go up and down."""
    closes = [100 + (i % 17) - (i % 5) + i * 0.1 for i in range(260)]
    return PriceData(closes, [c + 1 for c in closes], [c - 1 for c in closes], closes,
                     [1000 + i for i in range(260)])


def show_values(script: str) -> None:
    """Calculate a script and print the last value of each line.

    :param script: The script.
    """
    outcome = run(script, made_up_prices())
    place = "on the price chart" if outcome.on_price else "in a panel"
    for label, series in outcome.outputs:
        last = "no value" if series[-1] is None else f"{series[-1]:,.2f}"
        print(f"  {label or '(no label)':<28} {place:<20} {last}")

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
    print("\nThe examples of the specification, last day:")
    for script in re.findall(r"```python\n(.*?)```", SPECIFICATION.read_text("utf-8"), re.S):
        show_values(script)
    print("\nDividing by zero:")
    show_values('panel(close / 0, "Impossible")')
    return 0


if __name__ == "__main__":
    sys.exit(main())
