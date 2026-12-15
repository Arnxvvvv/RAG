from __future__ import annotations

import re
from dataclasses import dataclass

_WHITESPACE_RE = re.compile(r"[ \t]+")
_BLANK_LINES_RE = re.compile(r"\n{3,}")
_UNIT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])|[\r\n]+")
_LIST_RE = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+")


@dataclass(frozen=True)
class Chunk:
    text: str
    page: int
    index: int


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = _WHITESPACE_RE.sub(" ", text)
    text = _BLANK_LINES_RE.sub("\n\n", text)
    return text.strip()


def _split_units(text: str) -> list[str]:
    """Split text into sentence-ish units while keeping list items separate."""
    units: list[str] = []
    paragraphs = re.split(r"\n\s*\n", text)
    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if not paragraph:
            continue

        # Keep a list together with the sentence that introduces it.
        if _LIST_RE.match(paragraph):
            normalized = re.sub(r"\s*\n\s*", " ", paragraph).strip()
            if units and units[-1].endswith(":"):
                units[-1] = f"{units[-1]} {normalized}"
            else:
                units.append(normalized)
            continue

        pieces = _UNIT_SPLIT_RE.split(paragraph)
        units.extend(piece.strip() for piece in pieces if piece.strip())
    return units


def _split_long_unit(unit: str, max_chars: int) -> list[str]:
    words = unit.split()
    if not words:
        return []

    pieces: list[str] = []
    current: list[str] = []
    current_len = 0
    for word in words:
        extra = len(word) + (1 if current else 0)
        if current and current_len + extra > max_chars:
            pieces.append(" ".join(current))
            current = [word]
            current_len = len(word)
        else:
            current.append(word)
            current_len += extra
    if current:
        pieces.append(" ".join(current))
    return pieces


def _overlap_tail(units: list[str], overlap_chars: int) -> tuple[list[str], int]:
    tail: list[str] = []
    length = 0
    for unit in reversed(units):
        addition = len(unit) + (1 if tail else 0)
        if length + addition > overlap_chars:
            break
        tail.insert(0, unit)
        length += addition
    return tail, length


def chunk_text(
    text: str,
    page: int,
    *,
    max_chars: int = 1000,
    overlap_chars: int = 160,
) -> list[Chunk]:
    """Pack sentence units into overlapping chunks without breaking words."""
    text = clean_text(text)
    if not text:
        return []

    max_chars = max(200, max_chars)
    overlap_chars = max(0, min(overlap_chars, max_chars // 2))

    units: list[str] = []
    for unit in _split_units(text):
        if len(unit) > max_chars:
            units.extend(_split_long_unit(unit, max_chars))
        else:
            units.append(unit)

    chunks: list[str] = []
    current: list[str] = []
    current_len = 0

    for unit in units:
        proposed_len = current_len + len(unit) + (1 if current else 0)
        if current and proposed_len > max_chars:
            chunks.append("\n".join(current))
            tail, tail_len = _overlap_tail(current, overlap_chars)
            if tail and tail_len + len(unit) + 1 > max_chars:
                tail, tail_len = [], 0
            current = tail
            current_len = tail_len

        current.append(unit)
        current_len += len(unit) + (1 if len(current) > 1 else 0)

    if current:
        chunks.append("\n".join(current))

    return [
        Chunk(text=chunk.strip(), page=page, index=index)
        for index, chunk in enumerate(chunks)
        if len(chunk.strip()) >= 20
    ]


def chunk_pages(
    pages: list[tuple[int, str]],
    *,
    max_chars: int = 1000,
    overlap_chars: int = 160,
) -> list[Chunk]:
    """Chunk each page independently so page citations stay accurate."""
    result: list[Chunk] = []
    for page_number, text in pages:
        result.extend(
            chunk_text(
                text,
                page=page_number,
                max_chars=max_chars,
                overlap_chars=overlap_chars,
            )
        )
    return result