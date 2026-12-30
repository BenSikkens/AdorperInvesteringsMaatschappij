"""The list of instruments the app follows, loaded from a CSV data file.

The constituent list lives in ``aexapp/data/instruments.csv`` and not in code,
so it can be edited when the index composition changes. A user can also point
the loader at their own file.
"""

from __future__ import annotations

import csv
from collections.abc import Sequence
from importlib import resources
from pathlib import Path

from aexapp.repository.models import Instrument

COLUMNS = ("symbol", "name", "type", "currency")
#: Optional extra column: the index symbols a stock is part of, separated by ";".
MEMBER_OF = "member_of"
#: Optional extra column, for an index: the region it is listed under.
REGION = "region"
#: Optional extra column, for an index: "yes" leaves it unused until the user ticks it.
OPTIONAL = "optional"
EXTRA_COLUMNS = (MEMBER_OF, REGION, OPTIONAL)
VALID_TYPES = ("index", "stock")


class InstrumentFileError(ValueError):
    """Raised when an instruments file is malformed."""


def load_instruments(path: Path | None = None) -> list[Instrument]:
    """Load instruments from a CSV file.

    The file needs the header ``symbol,name,type,currency``, optionally followed by
    ``member_of``, ``region`` and ``optional``. ``type`` must be ``index`` or ``stock``.
    Symbols must be unique.
    ``member_of`` names the index, or several separated by ``;``, that a stock is part
    of; it is empty for an index. A stock that names none counts for the first index.
    ``region`` and ``optional`` (``yes`` or empty) are for indexes only: a new index and
    its stocks are added by adding rows, without changing code.

    :param path: CSV file to read. Defaults to the list bundled with the app.
    :returns: Instruments in file order.
    :raises InstrumentFileError: If the header, a value or a symbol is invalid.
    """
    if path is None:
        text = resources.files("aexapp.data").joinpath("instruments.csv").read_text("utf-8")
        source = "bundled instruments.csv"
    else:
        text = Path(path).read_text("utf-8")
        source = str(path)
    return parse_instruments(text, source)


def parse_instruments(text: str, source: str = "instruments") -> list[Instrument]:
    """Parse and validate CSV text.

    :param text: Contents of an instruments CSV file.
    :param source: Name used in error messages.
    :returns: Instruments in file order.
    :raises InstrumentFileError: If the header, a value or a symbol is invalid.
    """
    reader = csv.DictReader(text.splitlines())
    header = tuple(reader.fieldnames or ())
    extra = header[len(COLUMNS):]
    if (header[:len(COLUMNS)] != COLUMNS or len(set(extra)) != len(extra)
            or not set(extra) <= set(EXTRA_COLUMNS)):
        raise InstrumentFileError(
            f"{source}: header must be {','.join(COLUMNS)}, optionally with "
            f"{', '.join(EXTRA_COLUMNS)}"
        )
    items: list[Instrument] = []
    seen: set[str] = set()
    for number, record in enumerate(reader, start=2):
        values = {key: (record.get(key) or "").strip() for key in COLUMNS}
        empty = [key for key, value in values.items() if not value]
        if empty:
            raise InstrumentFileError(f"{source}, line {number}: empty {', '.join(empty)}")
        if values["type"] not in VALID_TYPES:
            raise InstrumentFileError(
                f"{source}, line {number}: type must be one of {', '.join(VALID_TYPES)}"
            )
        if values["symbol"] in seen:
            raise InstrumentFileError(f"{source}, line {number}: duplicate {values['symbol']}")
        seen.add(values["symbol"])
        member_of = tuple(s.strip() for s in (record.get(MEMBER_OF) or "").split(";")
                          if s.strip())
        if member_of and values["type"] == "index":
            raise InstrumentFileError(
                f"{source}, line {number}: {MEMBER_OF} must be empty for an index"
            )
        region = (record.get(REGION) or "").strip()
        optional = (record.get(OPTIONAL) or "").strip()
        if (region or optional) and values["type"] != "index":
            raise InstrumentFileError(
                f"{source}, line {number}: {REGION} and {OPTIONAL} are only for an index"
            )
        if optional not in ("", "yes"):
            raise InstrumentFileError(f"{source}, line {number}: {OPTIONAL} must be yes or empty")
        items.append(Instrument(**values, member_of=member_of, region=region,
                                optional=optional == "yes"))
    indexes = {item.symbol for item in items if item.type == "index"}
    for item in items:
        unknown = [s for s in item.member_of if s not in indexes]
        if unknown:
            raise InstrumentFileError(
                f"{source}, {item.symbol}: {MEMBER_OF} names no index in this file: "
                f"{', '.join(unknown)}"
            )
    return items


def core_instruments(instruments: Sequence[Instrument]) -> list[Instrument]:
    """Leave out the optional indexes and the stocks that are only part of those.

    This is what the pre-filled database holds.

    :param instruments: The instrument list.
    :returns: The rest, in the same order.
    """
    optional = {i.symbol for i in instruments if i.optional}
    return [i for i in instruments
            if not i.optional and not (i.member_of and set(i.member_of) <= optional)]
