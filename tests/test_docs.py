"""Tests that the English and Dutch docs say the same thing and their links work."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
LANGUAGES = ("en", "nl")
LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"```[^\n]*\n(.*?)```", re.S)


def pages(language: str) -> dict[str, str]:
    """Read every Markdown page of one language.

    :param language: ``"en"`` or ``"nl"``.
    :returns: File name to text.
    """
    return {p.name: p.read_text(encoding="utf-8") for p in sorted((DOCS / language).glob("*.md"))}


def prose(text: str) -> str:
    """Return the text without fenced code blocks.

    :param text: A Markdown page.
    :returns: The page with each code block removed.
    """
    return FENCE.sub("", text)


def headings(text: str) -> list[str]:
    """Return the headings of a page, outside code blocks.

    :param text: A Markdown page.
    :returns: Heading lines such as ``"## Rules"``.
    """
    return re.findall(r"^#{1,6} .*$", prose(text), re.M)


def slug(heading: str) -> str:
    """Return the anchor GitHub makes for a heading.

    :param heading: Heading text without the leading ``#`` marks.
    :returns: For example ``"a-pre-filled-database-optional"``.
    """
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower().replace("`", ""))
    return text.replace(" ", "-")


def anchors(text: str) -> set[str]:
    """Return the anchors a page offers.

    :param text: A Markdown page.
    :returns: Slugs of all its headings.
    """
    return {slug(h.lstrip("#")) for h in headings(text)}


def test_both_languages_have_the_same_pages():
    """Every English page has a Dutch page and the other way round."""
    assert set(pages("en")) == set(pages("nl"))
    assert pages("en"), "no docs found"


@pytest.mark.parametrize("name", sorted(pages("en")))
def test_pages_have_the_same_structure(name):
    """Same headings (level and number), code blocks, table rows, list items and links."""
    en, nl = pages("en")[name], pages("nl")[name]

    def levels(text):
        return [h.split(" ")[0] for h in headings(text)]

    def rows(text):
        return len(re.findall(r"^\|", prose(text), re.M))

    def items(text):
        return len(re.findall(r"^\s*(?:[-*]|\d+\.) ", prose(text), re.M))

    def targets(text):
        return [t.split("#")[0] for t in LINK.findall(text) if not t.startswith("#")]

    assert levels(en) == levels(nl), "headings differ"
    assert len(FENCE.findall(en)) == len(FENCE.findall(nl)), "code blocks differ"
    assert rows(en) == rows(nl), "table rows differ"
    assert items(en) == items(nl), "list items differ"
    assert targets(en) == targets(nl), "links differ"


@pytest.mark.parametrize("language", LANGUAGES)
def test_relative_links_and_anchors_resolve(language):
    """Every link to a file or a heading points at something that exists."""
    broken = []
    for name, text in pages(language).items():
        page = DOCS / language / name
        for target in LINK.findall(text):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            path, _, fragment = target.partition("#")
            file = (page.parent / path).resolve() if path else page
            if not file.exists():
                broken.append(f"{language}/{name}: {target}")
            elif fragment and file.suffix == ".md":
                if fragment not in anchors(file.read_text(encoding="utf-8")):
                    broken.append(f"{language}/{name}: {target} (no such heading)")
    assert not broken, "\n".join(broken)


def test_index_points_at_both_languages():
    """The docs index links the start page of each language."""
    text = (DOCS / "README.md").read_text(encoding="utf-8")
    for language in LANGUAGES:
        assert f"{language}/README.md" in text


def test_docs_do_not_link_to_the_local_backlog():
    """``backlog/`` is git-ignored, so a link to it would be broken for everyone else."""
    for language in LANGUAGES:
        for name, text in pages(language).items():
            assert "](../../backlog" not in text and "](../backlog" not in text, name
