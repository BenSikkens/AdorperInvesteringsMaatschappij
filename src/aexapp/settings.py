"""User preferences stored as JSON in the per-user data folder.

The file (``settings.json``, see :func:`aexapp.paths.app_data_dir`) lives
outside the program folder, so settings survive upgrades and reinstalls.

The store never raises because of the file. A missing file gives the
defaults; a damaged file is moved aside to ``settings.json.corrupt`` (so
nothing is lost), logged, and replaced by the defaults. A failed save is
logged and reported through the return value.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any

from aexapp.custom_indicators import CustomIndicator, read_saved, to_saved
from aexapp.explanations import DEFAULT_LANGUAGE, normalise_language
from aexapp.paths import default_settings_path
from aexapp.staleness import DEFAULT_STALE_AFTER_DAYS

log = logging.getLogger(__name__)

#: Values used when a key was never set. ``None`` means "no choice made yet".
DEFAULTS: dict[str, Any] = {
    "watchlist": None,
    "software_rendering": False,
    "indicators": None,
    "stale_after_days": DEFAULT_STALE_AFTER_DAYS,
    "chart_layout": None,
    "language": DEFAULT_LANGUAGE,
    "startup_skip": [],
    "unused_indexes": [],
    "added_indexes": [],
    "shortlist_folded": False,
    "custom_indicators": None,
}

WATCHLIST = "watchlist"
SOFTWARE_RENDERING = "software_rendering"
INDICATORS = "indicators"
STALE_AFTER_DAYS = "stale_after_days"
CHART_LAYOUT = "chart_layout"
LANGUAGE = "language"
STARTUP_SKIP = "startup_skip"
UNUSED_INDEXES = "unused_indexes"
ADDED_INDEXES = "added_indexes"
SHORTLIST_FOLDED = "shortlist_folded"
CUSTOM_INDICATORS = "custom_indicators"


class Settings:
    """Key-value preferences persisted to a JSON file.

    Values must be JSON-serialisable. Every :meth:`set` is saved at once, with
    an atomic write so a crash cannot leave a half-written file.

    :param path: Settings file; defaults to ``settings.json`` in the per-user
        data folder. A missing or damaged file gives the defaults.
    """

    def __init__(self, path: Path | None = None) -> None:
        """Load the settings file, falling back to defaults when unusable."""
        self.path = Path(path) if path else default_settings_path()
        self._values: dict[str, Any] = self._load()

    def get(self, key: str, default: Any = None) -> Any:
        """Return a setting.

        :param key: Setting name.
        :param default: Returned when the key is unset and has no built-in default.
        :returns: The stored value, else the built-in default, else ``default``.
        """
        if key in self._values:
            return self._values[key]
        return DEFAULTS.get(key, default)

    def set(self, key: str, value: Any) -> bool:
        """Change a setting and save the file.

        :param key: Setting name.
        :param value: A JSON-serialisable value.
        :returns: ``True`` if the file was saved, ``False`` if saving failed
            (the new value still applies until the app closes).
        """
        self._values[key] = value
        return self._save()

    def reset(self, key: str) -> bool:
        """Forget a setting so its default applies again, and save.

        :param key: Setting name; unknown keys are ignored.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        self._values.pop(key, None)
        return self._save()

    @property
    def watchlist(self) -> list[str] | None:
        """Symbols the user chose to watch, or ``None`` if no choice was made yet."""
        value = self.get(WATCHLIST)
        if value is None:
            return None
        if isinstance(value, list) and all(isinstance(s, str) for s in value):
            return list(value)
        log.warning("Ignoring invalid watchlist setting: %r", value)
        return None

    def set_watchlist(self, symbols: Sequence[str]) -> bool:
        """Store the watchlist selection (order and duplicates: first occurrence kept).

        :param symbols: Tickers to watch, in display order.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        return self.set(WATCHLIST, list(dict.fromkeys(symbols)))

    @property
    def software_rendering(self) -> bool:
        """Whether the user chose software rendering (for old graphics drivers)."""
        value = self.get(SOFTWARE_RENDERING)
        if isinstance(value, bool):
            return value
        log.warning("Ignoring invalid software_rendering setting: %r", value)
        return False

    def set_software_rendering(self, enabled: bool) -> bool:
        """Store the rendering mode; it applies the next time the app starts.

        :param enabled: ``True`` for software rendering.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        return self.set(SOFTWARE_RENDERING, bool(enabled))

    @property
    def indicators(self) -> dict | None:
        """The saved indicator choice for charts, or ``None`` if none was saved yet.

        The content is not checked here; :meth:`aexapp.chartdata.IndicatorSettings.from_dict`
        reads it tolerantly.
        """
        value = self.get(INDICATORS)
        if value is None or isinstance(value, dict):
            return value
        log.warning("Ignoring invalid indicators setting: %r", value)
        return None

    def set_indicators(self, data: dict) -> bool:
        """Store the indicator choice (which are on, per chart type, and their parameters).

        :param data: JSON-ready nested dictionaries, as made by
            :meth:`aexapp.chartdata.IndicatorSettings.to_dict`.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        return self.set(INDICATORS, data)

    @property
    def chart_layout(self) -> str | None:
        """The saved arrangement of the panels of a chart window (text), or ``None``.

        The text is made by :func:`aexapp.workspace.encode_layout`; a value that is not text
        is ignored.
        """
        value = self.get(CHART_LAYOUT)
        if value is None or isinstance(value, str):
            return value
        log.warning("Ignoring invalid chart_layout setting: %r", value)
        return None

    def set_chart_layout(self, layout: str) -> bool:
        """Store the arrangement of the panels of a chart window.

        :param layout: Text from :func:`aexapp.workspace.encode_layout`.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        return self.set(CHART_LAYOUT, str(layout))

    @property
    def language(self) -> str:
        """The language of the indicator guide and tooltips: ``"en"`` (default) or ``"nl"``.

        A missing, unknown or wrongly typed value in the file gives English, without an error.
        """
        return normalise_language(self.get(LANGUAGE))

    def set_language(self, language: str) -> bool:
        """Store the language of the indicator guide and tooltips.

        :param language: ``"en"`` or ``"nl"``; anything else is stored as English.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        return self.set(LANGUAGE, normalise_language(language))

    @property
    def stale_after_days(self) -> int:
        """How many days old the newest price may be before the app warns (default 3).

        A missing, non-integer or negative value gives the default.
        """
        value = self.get(STALE_AFTER_DAYS)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
        log.warning("Ignoring invalid stale_after_days setting: %r", value)
        return DEFAULT_STALE_AFTER_DAYS

    def set_stale_after_days(self, days: int) -> bool:
        """Store the staleness threshold.

        :param days: Warn when the newest stored price is more than this many days old.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        return self.set(STALE_AFTER_DAYS, int(days))

    @property
    def startup_skip(self) -> set[str]:
        """What is *not* downloaded at startup: index tickers and ``"shortlist"``."""
        value = self.get(STARTUP_SKIP)
        if isinstance(value, list) and all(isinstance(s, str) for s in value):
            return set(value)
        log.warning("Ignoring invalid startup_skip setting: %r", value)
        return set()

    def set_startup_skip(self, skipped: Collection[str]) -> bool:
        """Store what is not downloaded at startup.

        :param skipped: Index tickers and ``"shortlist"`` that are unticked.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        return self.set(STARTUP_SKIP, sorted(skipped))

    @property
    def unused_indexes(self) -> set[str]:
        """The tickers of the indexes the user does not use."""
        value = self.get(UNUSED_INDEXES)
        if isinstance(value, list) and all(isinstance(s, str) for s in value):
            return set(value)
        log.warning("Ignoring invalid unused_indexes setting: %r", value)
        return set()

    def set_unused_indexes(self, unused: Collection[str]) -> bool:
        """Store which indexes are not used.

        :param unused: Index tickers that are unticked.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        return self.set(UNUSED_INDEXES, sorted(unused))

    @property
    def added_indexes(self) -> set[str]:
        """The tickers of the optional indexes the user has ticked."""
        value = self.get(ADDED_INDEXES)
        if isinstance(value, list) and all(isinstance(s, str) for s in value):
            return set(value)
        log.warning("Ignoring invalid added_indexes setting: %r", value)
        return set()

    def set_added_indexes(self, added: Collection[str]) -> bool:
        """Store which optional indexes are used.

        :param added: Tickers of the optional indexes that are ticked.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        return self.set(ADDED_INDEXES, sorted(added))

    @property
    def shortlist_folded(self) -> bool:
        """Whether the shortlist panel of the start page is folded away."""
        value = self.get(SHORTLIST_FOLDED)
        if isinstance(value, bool):
            return value
        log.warning("Ignoring invalid shortlist_folded setting: %r", value)
        return False

    def set_shortlist_folded(self, folded: bool) -> bool:
        """Store whether the shortlist panel is folded away.

        :param folded: ``True`` when folded.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        return self.set(SHORTLIST_FOLDED, bool(folded))

    @property
    def custom_indicators(self) -> list[CustomIndicator]:
        """The investor's own indicators; damaged entries are left out and logged."""
        found, damaged = read_saved(self.get(CUSTOM_INDICATORS))
        if damaged:
            log.warning("Leaving out %d damaged entries of custom_indicators", len(damaged))
        return found

    @property
    def damaged_custom_indicators(self) -> int:
        """How many saved entries are not an indicator."""
        return len(read_saved(self.get(CUSTOM_INDICATORS))[1])

    def set_custom_indicators(self, indicators: Sequence[CustomIndicator]) -> bool:
        """Store the investor's own indicators.

        Entries that are damaged stay in the file, so that nothing typed there is lost.

        :param indicators: All of them.
        :returns: ``True`` if the file was saved, ``False`` if saving failed.
        """
        damaged = read_saved(self.get(CUSTOM_INDICATORS))[1]
        return self.set(CUSTOM_INDICATORS, to_saved(indicators) + damaged)

    def _load(self) -> dict[str, Any]:
        """Read the file, tolerating a missing, unreadable or damaged one."""
        try:
            text = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            log.debug("No settings file at %s; using defaults", self.path)
            return {}
        except UnicodeDecodeError as exc:
            self._set_aside(exc)
            return {}
        except OSError:
            log.exception("Could not read settings file %s; using defaults", self.path)
            return {}
        try:
            data = json.loads(text)
            if not isinstance(data, dict):
                raise ValueError(f"expected a JSON object, found {type(data).__name__}")
        except ValueError as exc:
            self._set_aside(exc)
            return {}
        return data

    def _set_aside(self, reason: Exception) -> None:
        """Move a damaged file out of the way so it is not overwritten blindly."""
        aside = self.path.with_name(self.path.name + ".corrupt")
        try:
            os.replace(self.path, aside)
            where = f"moved to {aside}"
        except OSError:
            where = "could not be moved aside"
        log.warning(
            "Settings file %s is damaged (%s) and %s; using defaults", self.path, reason, where
        )

    def _save(self) -> bool:
        """Write the file atomically; log and report failure instead of raising."""
        tmp = self.path.with_name(self.path.name + ".tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(self._values, indent=2, sort_keys=True), encoding="utf-8")
            os.replace(tmp, self.path)
        except (OSError, TypeError, ValueError):
            log.exception("Could not save settings to %s", self.path)
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
            return False
        return True
