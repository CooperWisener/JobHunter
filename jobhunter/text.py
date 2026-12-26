"""Shared text normalization for matching titles/keywords."""
from __future__ import annotations

import re

_NON_WORD = re.compile(r"[^a-z0-9+#]+")


def norm(text: str | None) -> str:
    """Lowercase, punctuation -> spaces, collapsed. 'Sr. Data-Analyst' -> 'sr data analyst'."""
    return _NON_WORD.sub(" ", (text or "").lower()).strip()


def has_phrase(normalized_text: str, phrase: str) -> bool:
    """Whole-word/phrase match. has_phrase('leadership team', 'lead') -> False."""
    p = norm(phrase)
    return bool(p) and f" {p} " in f" {normalized_text} "
