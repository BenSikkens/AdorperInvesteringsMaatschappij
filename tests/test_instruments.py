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


#: How many stocks the bundled list has for every index, in the order of the screen.
STOCKS = {
    "^AEX": 30, "^AMX": 25, "ASCX.AS": 20,
    "^GDAXI": 40, "^MDAXI": 50, "^SDAXI": 70, "^TECDAX": 30,
    "^BFX": 20, "^FCHI": 40,
    "^STOXX50E": 50, "^STOXX": 600,
    "^IBEX": 35, "FTSEMIB.MI": 40, "PSI20.LS": 16,
    "^ATX": 20, "^ISEQ": 19, "^OMXH25": 25,
    "^FTSE": 100, "^FTMC": 250, "^SSMI": 20, "^OMX": 30, "^OMXC25": 25, "OBX.OL": 24,
    "^GSPC": 503, "^DJI": 30, "^NDX": 101, "^IXIC": 3348, "^RUT": 1935, "^VIX": 0,
    "^N225": 225, "^HSI": 85, "^AXJO": 194, "^GSPTSE": 212, "^BVSP": 76, "^NSEI": 50,
}


def test_bundled_list_has_its_indexes_and_their_stocks():
    """Ship every index with its stocks, each stock once."""
    items = load_instruments()
    by_symbol = {i.symbol: i for i in items}
    stocks = [i for i in items if i.type == "stock"]
    for index, count in STOCKS.items():
        assert by_symbol[index].type == "index"
        assert len([i for i in stocks if index in i.member_of]) == count, index
    assert {i.symbol for i in items if i.type == "index"} == set(STOCKS)
    assert len(by_symbol) == len(items)
    assert all(i.name and i.currency for i in items)


def test_a_stock_in_several_indexes_is_listed_once():
    """One row, compared with its national index first; no second euro line of a company."""
    by_symbol = {i.symbol: i for i in load_instruments()}
    assert by_symbol["ASML.AS"].member_of == ("^AEX", "^STOXX50E", "^STOXX")
    assert by_symbol["AIR.DE"].member_of == ("^GDAXI", "^FCHI", "^STOXX50E", "^STOXX")
    assert not {"AIR.PA", "MT.PA", "MTS.MC", "STLAP.PA", "STMPA.PA"} & set(by_symbol)


def test_london_prices_are_in_pence():
    """A London share is quoted in pence, its index in pounds."""
    by_symbol = {i.symbol: i for i in load_instruments()}
    assert by_symbol["BP.L"].currency == "GBp" and by_symbol["^FTSE"].currency == "GBP"
    assert by_symbol["NESN.SW"].currency == "CHF"


def test_us_and_world_stocks_carry_their_own_currency_and_index():
    """A stock in several indices is one row, compared with the S&P 500 before the others."""
    by_symbol = {i.symbol: i for i in load_instruments()}
    assert by_symbol["AAPL"].member_of == ("^GSPC", "^DJI", "^NDX", "^IXIC")
    assert by_symbol["AAPL"].currency == "USD" and by_symbol["7203.T"].currency == "JPY"
    assert by_symbol["0005.HK"].currency == "HKD" and by_symbol["^NSEI"].currency == "INR"
    assert not any("^VIX" in i.member_of for i in by_symbol.values())


def test_the_new_indexes_are_optional_and_grouped_by_region():
    """Only the AEX and DAX are used from the start and pre-filled."""
    items = load_instruments()
    assert {i.symbol for i in items if i.optional} == set(STOCKS) - {"^AEX", "^GDAXI"}
    assert [symbols[0] for _, symbols in index_members(items)] == list(STOCKS)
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
