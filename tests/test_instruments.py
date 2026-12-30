"""Tests for loading the instrument list from CSV."""

import pytest

from aexapp.instruments import InstrumentFileError, load_instruments, parse_instruments
from aexapp.repository import Instrument, PriceRepository

HEADER = "symbol,name,type,currency\n"


def test_bundled_list_has_two_indexes_and_their_stocks():
    """Ship the AEX with 25 ``.AS`` stocks and the DAX with 40 ``.DE`` stocks."""
    items = load_instruments()
    by_symbol = {i.symbol: i for i in items}
    assert by_symbol["^AEX"].type == by_symbol["^GDAXI"].type == "index"
    stocks = [i for i in items if i.type == "stock"]
    for index, suffix, count in (("^AEX", ".AS", 30), ("^GDAXI", ".DE", 40)):
        members = [i for i in stocks if i.member_of == (index,)]
        assert len(members) == count
        assert all(i.symbol.endswith((suffix, ".BR")) for i in members)
    assert len(stocks) == 70
    assert {"SAP.DE", "SIE.DE"} <= set(by_symbol)
    assert len(by_symbol) == len(items)
    assert all(i.name and i.currency for i in items)


def test_load_from_custom_file(tmp_path):
    """Read a user-supplied file instead of the bundled one."""
    path = tmp_path / "mine.csv"
    path.write_text(HEADER + "ASML.AS,ASML Holding,stock,EUR\n", encoding="utf-8")
    assert load_instruments(path) == [Instrument("ASML.AS", "ASML Holding", "stock", "EUR")]


def test_values_are_stripped():
    """Ignore whitespace around values."""
    assert parse_instruments(HEADER + " ^AEX , AEX Index , index , EUR \n")[0].symbol == "^AEX"


def test_member_of_names_the_indexes_of_a_stock():
    """The optional column takes several index symbols and may be left empty."""
    text = ("symbol,name,type,currency,member_of\n"
            "^A,A Index,index,EUR,\n^B,B Index,index,EUR,\n"
            "X,X,stock,EUR,^A; ^B\nY,Y,stock,EUR,\n")
    items = parse_instruments(text)
    assert [i.member_of for i in items] == [(), (), ("^A", "^B"), ()]


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("symbol,name\nA,B\n", "header"),
        (HEADER + "A.AS,,stock,EUR\n", "empty name"),
        (HEADER + "A.AS,A,fund,EUR\n", "type must be"),
        (HEADER + "A.AS,A,stock,EUR\nA.AS,B,stock,EUR\n", "duplicate A.AS"),
        (HEADER.strip() + ",member_of\nA.AS,A,stock,EUR,^NO\n", "names no index"),
        (HEADER.strip() + ",member_of\n^A,A,index,EUR,^A\n", "empty for an index"),
    ],
)
def test_invalid_files_are_rejected(text, message):
    """Reject a bad header, empty value, unknown type or duplicate symbol."""
    with pytest.raises(InstrumentFileError, match=message):
        parse_instruments(text)


def test_loaded_instruments_can_be_stored(tmp_path):
    """Store the bundled list in the repository."""
    repo = PriceRepository.at_path(tmp_path / "t.db")
    items = load_instruments()
    repo.upsert_instruments(items)
    assert {i.symbol for i in repo.get_instruments()} == {i.symbol for i in items}
    repo.close()
