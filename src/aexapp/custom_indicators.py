"""The investor's own indicators: a name, a script and whether it is drawn.

No Qt and no database. The language of a script is that of :mod:`aexapp.script_parser`.
"""

from __future__ import annotations

from collections.abc import Collection
from dataclasses import dataclass

from aexapp.script_parser import check

MAX_NAME = 40
#: How many indicators can be kept.
MAX_INDICATORS = 20


@dataclass(frozen=True)
class CustomIndicator:
    """One indicator the investor wrote.

    :param name: What it is called in the checklist and the legend.
    :param script: The text in the indicator language.
    :param on: Whether charts draw it.
    """

    name: str
    script: str
    on: bool = True

    @property
    def problem(self) -> str | None:
        """What is wrong with the script, or ``None``."""
        return check(self.script)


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
