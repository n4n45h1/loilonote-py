"""Markdown conversion tests, including bold ranges and UTF-16 positions."""

import io
import json
import zipfile

from loilonote.markdown import (
    blocks_to_markdown,
    markdown_to_blocks,
    note_to_markdown,
    parse_inline,
)


def test_parse_inline_bold():
    text, spans = parse_inline("ab**cd**ef")
    assert text == "abcdef"
    assert spans == [(2, 4)]


def test_parse_inline_bold_japanese():
    text, spans = parse_inline("普通と**太字**です")
    assert text == "普通と太字です"
    assert spans == [(3, 5)]


def test_markdown_to_blocks_heading_levels():
    blocks = markdown_to_blocks("# 大\n\n## 中\n\n### 小\n\n本文")
    sizes = [block.font_size for block in blocks]
    assert sizes[0] > sizes[1] > sizes[2] > sizes[3]


def test_bullet_becomes_dot():
    blocks = markdown_to_blocks("- 項目")
    assert blocks[0].text.startswith("• ")


def test_bold_roundtrip_survives_emoji():
    """UTF-16 surrogate pairs must not shift bold span positions."""
    text, spans = parse_inline("😀abc**def**ghi")
    assert text == "😀abcdefghi"
    start, end = spans[0]
    assert text[start:end] == "def"


def test_blocks_to_markdown_rewraps_bold():
    text, spans = parse_inline("a**b**c")
    blocks = markdown_to_blocks("a**b**c")
    assert blocks_to_markdown(blocks) == "a**b**c"


def _note_with_cards(cards_frames):
    body = {
        "format": "note",
        "version": "3.15.0.0",
        "data": {
            "frames": cards_frames,
            "tree_states": [],
            "connections": [],
            "metadata": {},
            "favorite_items": [],
            "fold_states": [],
            "group_states": [],
            "pinned_items": [],
        },
        "features": ["sheet", "hangingPunctuation"],
    }
    header = {"format": "note", "format_version": "3.15.0.0"}
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("body", json.dumps(body))
        z.writestr("header", json.dumps(header))
        z.writestr("version", "1")
    return out.getvalue()


def test_add_markdown_creates_bold_ranges():
    from loilonote._formats.note import add_text_card

    base = _note_with_cards([])
    data, version, _ = add_text_card(
        base,
        "普通と太字です",
        author_id=1,
        author_name="Tester",
        device_id="d" * 32,
        bold_spans=[(3, 5)],
    )
    with zipfile.ZipFile(
        io.BytesIO(data.content if hasattr(data, "content") else data)
    ) as z:
        body = json.loads(z.read("body"))
    frame = body["data"]["frames"][0]
    title = frame["gadgets"]["title"]
    bold_indexes = {
        i
        for i, a in enumerate(title["attributes"])
        if a["type"] == "font" and a["value"].get("bold")
    }
    bold_ranges = [
        e["range"] for e in title["attribute_ranges"] if e["index"] in bold_indexes
    ]
    assert bold_ranges == [{"location": 3, "length": 2}]


def test_add_markdown_bold_after_emoji():
    """Bold after a surrogate pair must land at the right UTF-16 position."""
    from loilonote._formats.note import add_text_card

    base = _note_with_cards([])
    text = "😀ab"
    data, _, _ = add_text_card(
        base,
        text,
        author_id=1,
        author_name="Tester",
        device_id="d" * 32,
        bold_spans=[(1, 3)],
    )
    with zipfile.ZipFile(
        io.BytesIO(data.content if hasattr(data, "content") else data)
    ) as z:
        body = json.loads(z.read("body"))
    title = body["data"]["frames"][0]["gadgets"]["title"]
    bold_indexes = {
        i
        for i, a in enumerate(title["attributes"])
        if a["type"] == "font" and a["value"].get("bold")
    }
    bold_ranges = [
        e["range"] for e in title["attribute_ranges"] if e["index"] in bold_indexes
    ]
    # emoji = 2 UTF-16 units, so bold "ab" starts at 2
    assert bold_ranges == [{"location": 2, "length": 2}]


def test_note_to_markdown_extracts_bold():
    frame = {
        "id": "c1",
        "type": "title",
        "metadata": {"position": {"left": 0, "top": 0}},
        "content": {},
        "gadgets": {
            "title": {
                "text": "ab太字cd",
                "attributes": [
                    {"type": "font", "value": {"bold": False, "size": 30}},
                    {"type": "font", "value": {"bold": True, "size": 30}},
                ],
                "attribute_ranges": [
                    {"index": 1, "range": {"location": 2, "length": 2}},
                ],
            }
        },
    }

    class FakeCard:
        def __init__(self, raw):
            self.raw = raw
            self.kind = "title"
            self.text = raw["gadgets"]["title"]["text"]

    class FakeNote:
        cards = [FakeCard(frame)]

    assert note_to_markdown(FakeNote()) == "ab**太字**cd"


def test_note_to_markdown_orders_top_to_bottom():
    def frame(card_id, top, text):
        return {
            "id": card_id,
            "metadata": {"position": {"left": 0, "top": top}},
            "content": {},
            "gadgets": {
                "title": {"text": text, "attributes": [], "attribute_ranges": []}
            },
        }

    class FakeCard:
        def __init__(self, raw):
            self.raw = raw
            self.kind = "title"
            self.text = raw["gadgets"]["title"]["text"]

    class FakeNote:
        cards = [
            FakeCard(frame("b", 200, "second")),
            FakeCard(frame("a", 100, "first")),
        ]

    assert note_to_markdown(FakeNote()) == "first\n\nsecond"
