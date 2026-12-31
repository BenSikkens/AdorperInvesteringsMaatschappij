"""The investor's own indicators: a name, a script and whether it is drawn.

No Qt and no database. The language of a script is that of :mod:`aexapp.script_parser`.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from pathlib import Path

from aexapp.script_parser import MAX_CHARACTERS, check

MAX_NAME = 40
#: The first line of an exported indicator, and the start of the line with its name.
FILE_HEADER = "# AI-mij indicator"
NAME_LINE = "# name:"
#: How many indicators can be kept.
MAX_INDICATORS = 20


@dataclass(frozen=True)
class CustomIndicator:
    """One indicator the investor wrote.

    :param name: What it is called in the checklist and the legend.
    :param script: The text in the indicator language.
    :param on: Whether charts draw it.
    :param in_use: Whether charts offer it at all.
    """

    name: str
    script: str
    on: bool = True
    in_use: bool = True

    @property
    def problem(self) -> str | None:
        """What is wrong with the script, or ``None``."""
        return check(self.script)


class IndicatorFileError(ValueError):
    """An exported indicator that cannot be written or read; the message is for the investor."""


def read_saved(value: object) -> tuple[list[CustomIndicator], list[object]]:
    """Read what the settings file holds, keeping apart what is damaged.

    A script with a mistake in it is not damage: it is listed, so it can be put right.

    :param value: The saved value; ``None`` when there is none.
    :returns: The indicators, and the entries that are not an indicator.
    """
    if value is None:
        return [], []
    if not isinstance(value, list):
        return [], [value]
    found: list[CustomIndicator] = []
    damaged: list[object] = []
    for entry in value:
        name = entry.get("name") if isinstance(entry, dict) else None
        script = entry.get("script") if isinstance(entry, dict) else None
        on = entry.get("on", True) if isinstance(entry, dict) else None
        used = entry.get("in_use", True) if isinstance(entry, dict) else None
        if (isinstance(name, str) and isinstance(script, str) and isinstance(on, bool)
                and isinstance(used, bool)
                and name_problem(name.strip(), [i.name for i in found]) is None):
            found.append(CustomIndicator(name.strip(), script, on, used))
        else:
            damaged.append(entry)
    return found, damaged


def to_saved(indicators: Sequence[CustomIndicator]) -> list[dict]:
    """Turn indicators into what the settings file holds.

    :param indicators: The indicators.
    """
    return [{"name": i.name, "script": i.script, "on": i.on,
             **({} if i.in_use else {"in_use": False})} for i in indicators]


def export_indicator(indicator: CustomIndicator, path: Path) -> None:
    """Write one indicator to a text file that can be imported again.

    :param indicator: The indicator.
    :param path: The file.
    :raises IndicatorFileError: If the file cannot be written.
    """
    text = f"{FILE_HEADER}\n{NAME_LINE} {indicator.name}\n{indicator.script.rstrip()}\n"
    try:
        Path(path).write_text(text, encoding="utf-8")
    except OSError as exc:
        raise IndicatorFileError(f"The file could not be written: {exc.strerror}.") from exc


def import_indicator(path: Path, others: Collection[str]) -> CustomIndicator:
    """Read an indicator from a text file.

    The name comes from the ``# name:`` line, else from the file name; a number is added
    when the name is taken.

    :param path: The file.
    :param others: The names already in use.
    :raises IndicatorFileError: If the file cannot be read or its script has a mistake.
    """
    path = Path(path)
    try:
        with path.open(encoding="utf-8-sig") as handle:
            text = handle.read(MAX_CHARACTERS + 500)
    except UnicodeDecodeError as exc:
        raise IndicatorFileError("This is not a text file with an indicator.") from exc
    except OSError as exc:
        raise IndicatorFileError(f"The file could not be read: {exc.strerror}.") from exc
    name, lines = "", text.splitlines()
    if lines and lines[0].strip() == FILE_HEADER:
        lines = lines[1:]
    if lines and lines[0].startswith(NAME_LINE):
        name = lines[0][len(NAME_LINE):].strip()
        lines = lines[1:]
    script = "\n".join(lines) + "\n"
    problem = check(script)
    if problem:
        raise IndicatorFileError(f"The script in this file has a mistake. {problem}")
    wanted = (name or path.stem).strip()[:MAX_NAME] or "Imported indicator"
    free, number = wanted, 1
    while name_problem(free, others):
        number += 1
        free = f"{wanted[: MAX_NAME - 4]} {number}"
    return CustomIndicator(free, script)


def name_problem(name: str, others: Collection[str]) -> str | None:
    """Say why a name cannot be used.

    :param name: The wished name, already stripped.
    :param others: The names of the other indicators.
    :returns: The reason, or ``None`` when the name is fine.
    """
    if not name:
        return "Give the indicator a name."
    if len(name) > MAX_NAME:
        return f"A name has at most {MAX_NAME} characters."
    if name.casefold() in (other.casefold() for other in others):
        return "You already have an indicator with this name."
    return None
