"""Text cleanup helpers."""

from __future__ import annotations

import re
import unicodedata


SPACE_RE = re.compile(r"[ \t]+")
LINE_RE = re.compile(r"\n{3,}")


def strip_invisible(text: str) -> str:
    """Remove PDF control/invisible glyphs while preserving normal whitespace."""
    kept: list[str] = []
    for char in text:
        if char in "\n\t":
            kept.append(char)
            continue
        category = unicodedata.category(char)
        if category.startswith("C"):
            continue
        kept.append(char)
    return "".join(kept)


def clean_text(text: str) -> str:
    text = strip_invisible(text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [SPACE_RE.sub(" ", line).strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return LINE_RE.sub("\n\n", cleaned).strip()


def clean_inline(text: str) -> str:
    return SPACE_RE.sub(" ", clean_text(text).replace("\n", " ")).strip()


def slugify(value: str) -> str:
    value = value.lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-") or "item"
