"""Markdown conversion for notes, text-centric by design.

Images, strokes and nested structures cannot be fully represented in
Markdown; they degrade to placeholder lines on export and are not created
on import. Bold inline formatting (``**text**``) and heading levels are
preserved in both directions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_HEADING_SIZES = {1: 48.0, 2: 42.0, 3: 36.0}

_PLACEHOLDERS = {
    "stroke": "[手書き]",
    "image": "![画像]",
    "photo": "![写真]",
}


@dataclass
class Block:
    """One Markdown block: text plus bold spans in Python string indices."""

    text: str
    font_size: float = 30.0
    bold_spans: list[tuple[int, int]] = field(default_factory=list)


def _utf16_offset(text: str, py_index: int) -> int:
    return len(text[:py_index].encode("utf-16-le")) // 2


def _py_index(text: str, utf16_offset: int) -> int:
    units = 0
    for i, char in enumerate(text):
        units += 2 if ord(char) > 0xFFFF else 1
        if units > utf16_offset:
            return i
    return len(text)


def parse_inline(text: str) -> tuple[str, list[tuple[int, int]]]:
    """Strip ``**bold**`` markers, returning plain text and bold spans."""
    spans: list[tuple[int, int]] = []
    out = []
    cursor = 0
    for match in re.finditer(r"\*\*(.+?)\*\*", text, re.S):
        out.append(text[cursor : match.start()])
        start = sum(len(piece) for piece in out)
        out.append(match.group(1))
        spans.append((start, start + len(match.group(1))))
        cursor = match.end()
    out.append(text[cursor:])
    return "".join(out), spans


def markdown_to_blocks(md: str) -> list[Block]:
    """Parse Markdown into blocks: headings, bullets and paragraphs."""
    blocks: list[Block] = []
    paragraph: list[str] = []
    in_code = False

    def flush() -> None:
        if not paragraph:
            return
        text, spans = parse_inline("\n".join(paragraph))
        if text.strip():
            blocks.append(Block(text=text, bold_spans=spans))
        paragraph.clear()

    for line in md.splitlines():
        if line.strip().startswith("```"):
            flush()
            in_code = not in_code
            continue
        if in_code:
            if line.strip():
                blocks.append(Block(text=line))
            continue
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        heading = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        bullet = re.match(r"^[-*+]\s+(.*)$", stripped)
        numbered = re.match(r"^\d+\.\s+.*$", stripped)
        quote = re.match(r"^>\s?(.*)$", stripped)
        if heading:
            flush()
            level = min(len(heading.group(1)), 6)
            text, spans = parse_inline(heading.group(2))
            blocks.append(
                Block(
                    text=text,
                    font_size=_HEADING_SIZES.get(level, 32.0),
                    bold_spans=spans,
                )
            )
        elif bullet or numbered or quote:
            flush()
            content = bullet.group(1) if bullet else stripped
            if quote:
                content = quote.group(1)
            prefix = "• " if bullet else ""
            text, spans = parse_inline(prefix + content)
            blocks.append(
                Block(
                    text=text,
                    bold_spans=spans,
                )
            )
        else:
            paragraph.append(stripped)
    flush()
    return blocks


def blocks_to_markdown(blocks: list[Block]) -> str:
    """Render blocks back to Markdown, wrapping bold spans in ``**``."""
    parts = []
    for block in blocks:
        text = block.text
        for start, end in sorted(block.bold_spans, reverse=True):
            text = text[:start] + "**" + text[start:end] + "**" + text[end:]
        parts.append(text)
    return "\n\n".join(parts)


def note_to_markdown(note) -> str:
    """Export a note's text cards as Markdown, top-to-bottom.

    Non-text cards degrade to placeholder lines. Bold ranges are
    reconstructed as ``**bold**``.
    """
    entries = []
    for card in note.cards:
        position = card.raw.get("metadata", {}).get("position", {})
        key = (position.get("top", 0), position.get("left", 0))
        entries.append((key, card))
    lines = []
    for _, card in sorted(entries, key=lambda item: item[0]):
        if card.text:
            lines.append(_card_markdown(card))
        else:
            lines.append(_PLACEHOLDERS.get(card.kind or "", f"[{card.kind or 'card'}]"))
    return "\n\n".join(lines)


def _card_markdown(card) -> str:
    text = card.text or ""
    title = card.raw.get("gadgets", {}).get("title", {})
    attributes = title.get("attributes", [])
    ranges = title.get("attribute_ranges", [])
    bold_indexes = {
        i
        for i, attribute in enumerate(attributes)
        if attribute.get("type") == "font" and attribute.get("value", {}).get("bold")
    }
    spans = []
    for entry in ranges:
        if entry["index"] in bold_indexes:
            rng = entry["range"]
            start = _py_index(text, rng["location"])
            end = _py_index(text, rng["location"] + rng["length"])
            spans.append((start, end))
    return blocks_to_markdown([Block(text=text, bold_spans=spans)])
