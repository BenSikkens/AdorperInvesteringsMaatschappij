"""The saved arrangement of the panels of a chart window (no Qt; task 72, variant 3).

A chart window has panels (indicators, details) that can be moved, resized and hidden. Qt
describes such an arrangement as two byte strings. This module turns them into one piece of
text for the settings file and reads it back without ever failing: a damaged value just means
"use the default arrangement".
"""

from __future__ import annotations

import base64
import binascii
import json

#: Written into the text, so a later version can tell old arrangements apart.
LAYOUT_VERSION = 1


def encode_layout(state: bytes, geometry: bytes) -> str:
    """Turn the arrangement of the panels and the window position into text.

    :param state: The panels' arrangement (``QMainWindow.saveState``).
    :param geometry: The window's position and size (``QWidget.saveGeometry``).
    :returns: JSON text that is safe to keep in the settings file.
    """
    return json.dumps({
        "version": LAYOUT_VERSION,
        "state": base64.b64encode(bytes(state)).decode("ascii"),
        "geometry": base64.b64encode(bytes(geometry)).decode("ascii"),
    })


def decode_layout(text: object) -> tuple[bytes, bytes] | None:
    """Read an arrangement made by :func:`encode_layout`.

    :param text: The stored value; anything that is not valid text of the right shape
        (``None``, a number, damaged JSON, another version, bad base64) gives ``None``.
    :returns: ``(state, geometry)``, or ``None`` when there is nothing usable.
    """
    if not isinstance(text, str):
        return None
    try:
        data = json.loads(text)
        if not isinstance(data, dict) or data.get("version") != LAYOUT_VERSION:
            return None
        state = base64.b64decode(data["state"], validate=True)
        geometry = base64.b64decode(data["geometry"], validate=True)
    except (ValueError, KeyError, TypeError, binascii.Error):
        return None
    return (state, geometry) if state else None
