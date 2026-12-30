"""Tests for loading the instrument list from CSV."""

import pytest

from aexapp.instruments import (
    InstrumentFileError,
    core_instruments,
    load_instruments,
    parse_instruments,
)
from aexapp.repository import Instrument, PriceRepository
from aexapp.watchlist import index_members

HEADER = "symbol,name,type,currency\n"


def test_bundled_list_has_its_indexes_and_their_stocks():
    """Ship the AEX, AMX, AMS Next 20 and DAX, each with its full set of stocks."""
    items = load_instruments()
    by_symbol = {i.symbol: i for i in items}
    stocks = [i for i in items if i.type == "stock"]
    for index, count in (("^AEX", 30), ("^AMX", 25), ("ASCX.AS", 20), ("^GDAXI", 40)):
        assert by_symbol[index].type == "index"
        assert len([i for i in stocks if i.member_of == (index,)]) == count
    assert len(stocks) == 115
    assert {"SAP.DE", "SIE.DE"} <= set(by_symbol)
    assert len(by_symbol) == len(items)
    assert all(i.name and i.currency for i in items)


def test_the_new_indexes_are_optional_and_grouped_by_region():
    """AMX and AMS Next 20 are not used until ticked; only AEX and DAX are pre-filled."""
    items = load_instruments()
    assert {i.symbol for i in items if i.optional} == {"^AMX", "ASCX.AS"}
    assert [label for label, _ in index_members(items)] == ["AEX", "AMX", "AMS Next 20", "DAX"]
    core = core_instruments(items)
    assert [i.symbol for i in core if i.type == "index"] == ["^AEX", "^GDAXI"]
    assert len(core) == 72


def test_an_index_is_added_with_rows_only():
    """Region and optional come from the file, and are only for an index."""
    text = (HEADER.strip() + ",member_of,region,optional\n"
            "^A,A Index,index,EUR,,Somewhere,yes\nX,X,stock,EUR,^A,,\n")
    index = parse_instruments(text)[0]
    assert index.region == "Somewhere" and index.optional
    assert core_instruments(parse_instruments(text)) == []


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
        (HEADER.strip() + ",region\nX,X,stock,EUR,Here\n", "only for an index"),
        (HEADER.strip() + ",optional\n^A,A,index,EUR,no\n", "yes or empty"),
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
