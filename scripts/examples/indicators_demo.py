"""Demonstrate the technical indicators (task 38).

Run from the project root::

    .venv/bin/python scripts/examples/indicators_demo.py [SYMBOL]

Without an argument it uses made-up closes and needs nothing else. With a symbol
(for example ``ASML.AS``) it reads that instrument's closes from the app's own
database, so start the app once first. It prints the last six days with SMA(20),
EMA(50), RSI(14), the Bollinger Bands and MACD, then shows that short input gives
empty values instead of an error. No Qt, no network.
"""

import math
import sys
from datetime import date, timedelta

from aexapp.indicators import bollinger, closes_of, ema, macd, rsi, sma
from aexapp.repository import PriceRepository, PriceRow


def made_up_rows() -> list[PriceRow]:
    """Build 250 days of invented closes: a slow rise with a wave on top.

    :returns: Price rows for the symbol ``DEMO``.
    """
    start = date(2026, 1, 1)
    return [
        PriceRow("DEMO", start + timedelta(days=i), 1, 1, 1,
                 100 + i * 0.1 + 5 * math.sin(i / 8), 1, 1)
        for i in range(250)
    ]


def cell(value: float | None, width: int = 9) -> str:
    """Format a number, or a dash for a missing value.

    :param value: The number or ``None``.
    :param width: Column width.
    :returns: Right-aligned text.
    """
    return f"{'-':>{width}}" if value is None else f"{value:>{width}.2f}"


def main(symbol: str | None) -> int:
    """Print the indicators of the last days.

    :param symbol: Ticker to read from the app's database, or ``None`` for made-up data.
    :returns: Process exit code.
    """
    if symbol:
        repo = PriceRepository()
        rows = repo.get_prices([symbol])
        repo.close()
        if not rows:
            print(f"No stored prices for {symbol}; start the app first.")
            return 1
    else:
        rows = made_up_rows()
    dates, closes = closes_of(rows)
    bands, lines = bollinger(closes), macd(closes)
    columns = {
        "close": closes, "SMA20": sma(closes, 20), "EMA50": ema(closes, 50),
        "RSI14": rsi(closes, 14), "BB up": bands.upper, "BB mid": bands.middle,
        "BB low": bands.lower, "MACD": lines.macd, "signal": lines.signal,
        "hist": lines.histogram,
    }
    print(f"{len(closes)} closes of {symbol or 'made-up data'}, last six days:\n")
    print(f"{'date':<11}" + "".join(f"{name:>9}" for name in columns))
    for i in range(len(dates) - 6, len(dates)):
        print(f"{dates[i].isoformat():<11}" + "".join(cell(v[i]) for v in columns.values()))

    print("\nShort input never raises, it gives None for every position:")
    print("  sma([1.0, 2.0], 20)        ->", sma([1.0, 2.0], 20))
    print("  rsi([], 14)                ->", rsi([], 14))
    print("  macd([1.0]).signal         ->", macd([1.0]).signal)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else None))
