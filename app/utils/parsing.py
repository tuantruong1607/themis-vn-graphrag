"""Strict parsing of values returned by an LLM."""

from __future__ import annotations

import unicodedata
from typing import Any

_TRUE = {"true", "có", "yes"}
_FALSE = {"false", "không", "no"}


def parse_bool(value: Any) -> bool | None:
    """Return the boolean an LLM meant, or None when it is not clearly one.

    ``bool("false")`` is True, so LLM output must never be cast directly.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        word = unicodedata.normalize("NFC", value).strip().casefold()
        if word in _TRUE:
            return True
        if word in _FALSE:
            return False
    return None
