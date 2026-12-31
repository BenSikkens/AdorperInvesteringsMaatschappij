"""Tests for the parser of the custom indicator language."""

import re
from pathlib import Path

import pytest

from aexapp.script_parser import Call, Number, ScriptError, check, parse

ROOT = Path(__file__).resolve().parent.parent


def examples(name: str) -> list[str]:
    """Return the indicator scripts of a documentation page, in both languages.

    :param name: File name of the page.
    :returns: The text of every ``python`` code block.
    """
    found = []
    for language in ("en", "nl"):
        page = ROOT / "docs" / language / name
        if page.exists():
            found += re.findall(r"```python\n(.*?)```", page.read_text("utf-8"), re.S)
    return found


@pytest.mark.parametrize("script", examples("indicator-language.md"))
def test_every_example_of_the_specification_is_a_script(script):
    """The documented examples parse."""
    assert check(script) is None


def test_where_it_is_drawn_and_what_it_is_called():
    """line() is on the price chart, panel() below it, with labels and levels."""
    program = parse('n = 20\nline(sma(close, n), "Average")\nline(close)\n')
    assert program.on_price and [o.label for o in program.outputs] == ["Average", ""]
    assert program.outputs[0].value == Call("sma", (program.outputs[0].value.arguments[0],
                                                     Number(20)))
    panel = parse("panel(rsi(close, 14))\nlevel(30)\nlevel(-5)\n")
    assert not panel.on_price and panel.levels == (30, -5)


def test_a_long_expression_continues_inside_brackets():
    """Brackets allow more lines; comments and empty lines are skipped."""
    assert check("# top\n\npanel((high\n       - low), 'Range')  # end\n") is None


@pytest.mark.parametrize(("script", "line", "said"), [
    ("import os\npanel(close)", 1, "cannot import"),
    ("from os import path\npanel(close)", 1, "cannot import"),
    ("x = open('secret')\npanel(x)", 1, "no function"),
    ("x = __import__('os')\npanel(x)", 1, "no function"),
    ("panel(eval('1'))", 1, "no function"),
    ("panel(close.__class__)", 1, "dot"),
    ("panel(close[0])", 1, "Square brackets"),
    ("panel([c for c in close])", 1, "not in the language"),
    ("x = lambda: 1\npanel(close)", 1, "own functions"),
    ("def f():\n    pass", 1, "own functions"),
    ("panel(close)\nfor c in close:\n    panel(c)", 2, "no loops"),
    ("while 1:\n    pass", 1, "no loops"),
    ("if close > 1:\n    panel(close)", 1, "no if blocks"),
    ("x = 'text'\npanel(x)", 1, "only for a label"),
    ("x = True\npanel(x)", 1, "Only numbers"),
    ("panel(close)\n\npanel(clsoe)", 3, "has no value"),
    ("panel(sma)", 1, "is a function"),
    ("panel(sma(close))", 1, "takes 2 values"),
    ("panel(sma(close, 0))", 1, "whole number"),
    ("panel(sma(close, 2.5))", 1, "whole number"),
    ("panel(sma(close, 5000))", 1, "whole number"),
    ("panel(sma(close, close))", 1, "whole number"),
    ("panel(sma(x=close, n=3))", 1, "without names"),
    ("close = 1\npanel(close)", 1, "already in the language"),
    ("a = 1\na = 2\npanel(a)", 2, "already has a value"),
    ("_a = 1\npanel(close)", 1, "starts with a letter"),
    ("a = b = 1\npanel(close)", 1, "one name"),
    ("a += 1\npanel(close)", 1, "new name"),
    ("a = 1; panel(close)", 1, "one statement"),
    ("close + 1", 1, "A line is"),
    ("panel(close)\nline(close)", 2, "not both"),
    ("line(close)\nlevel(1)", 2, "only goes with panel"),
    ("panel(close)\nlevel(close)", 2, "A level is a number"),
    ("panel(close, 7)", 1, "between quotes"),
    ("panel(close, 'x' * 50)", 1, "between quotes"),
    ("panel(close, '" + "x" * 41 + "')", 1, "at most 40"),
    ("panel(1 < close < 3)", 1, "two things"),
    ("panel(close in close)", 1, "Compare with"),
    ("panel(close % 2)", 1, "Only +"),
    ("panel(1e999)", 1, "too large"),
    ("panel(sma(close, 3)", 1, "not closed"),
    ("panel(close))", 1, "without an opening"),
    ("  panel(close)", 1, "indent"),
    ("panel(close +)", 1, "cannot be read"),
    ("panel(1 if close > 1)", 1, "needs 'else"),
])
def test_what_is_not_in_the_language_is_refused_with_its_line(script, line, said):
    """Unsafe and mistaken scripts give a plain message naming the line."""
    with pytest.raises(ScriptError) as caught:
        parse(script)
    assert caught.value.line == line
    assert said in caught.value.message
    assert str(caught.value).startswith(f"Line {line}: ")


@pytest.mark.parametrize(("script", "said"), [
    ("", "draws nothing"),
    ("x = 1", "draws nothing"),
    ("panel(close)\n" * 5, "at most 4"),
    ("panel(close)\n" + "level(1)\n" * 5, "at most 4"),
    ("#" * 4001, "longer than"),
    ("\n" * 101, "more than 100 lines"),
    ("".join(f"a{i} = close + close + close\n" for i in range(70)) + "panel(close)", "too long"),
    ("panel(" + "close+" * 400 + "close)", "too complicated"),
    ("panel(" + "-" * 100 + "close)", "too complicated"),
    ("panel(" * 500 + ")" * 500, ""),
    ("panel(close)\x00", "cannot be read"),
    ("".join(f"a{i} = sma(close, 1000)\n" for i in range(6)) + "panel(close)", "add up to more"),
])
def test_limits_and_odd_text_never_crash(script, said):
    """Anything typed gives a message, not an exception of another kind."""
    assert said in check(script)


def test_something_that_is_not_text_is_refused():
    """A damaged setting can hand over anything."""
    assert "has to be text" in check(None)
