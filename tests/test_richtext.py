import time

"""Text replacement semantics for the title gadget's attributed text."""

import io
import json
import zipfile

import pytest

from loilonote import ProtocolError
from loilonote._formats.note import add_text_card, set_card_text
from loilonote._formats.richtext import pack, replace_text, utf16_len

FONT = {"type": "font", "value": {"bold": False, "size": 30}}
BOLD = {"type": "font", "value": {"bold": True, "size": 30}}
RED = {"type": "foreground_color", "value": "#FFFF0000"}
STYLE = {"type": "paragraph_style", "value": {"line_spacing": 0}}

HEADER = {"format": "note", "format_version": "3.15.0.0", "updater": {"id": 1}}


def coverage(text, attributes, ranges):
    """Map each UTF-16 unit position to the attribute types covering it."""
    result = []
    for position in range(utf16_len(text)):
        types = set()
        for entry in ranges:
            rng = entry["range"]
            if rng["location"] <= position < rng["location"] + rng["length"]:
                types.add(attributes[entry["index"]]["type"])
        result.append(types)
    return result


def bold_coverage(text, attributes, ranges):
    result = []
    for position in range(utf16_len(text)):
        hit = False
        for entry in ranges:
            rng = entry["range"]
            attr = attributes[entry["index"]]
            if (
                attr["type"] == "font"
                and attr["value"].get("bold")
                and rng["location"] <= position < rng["location"] + rng["length"]
            ):
                hit = True
        result.append(hit)
    return result


def formatted(text, bold_span):
    """Realistic coverage: default font outside bold_span, bold inside it.

    Same-type ranges never overlap, like the client's addAttribute invariant.
    """
    total = utf16_len(text)
    start, end = bold_span
    attrs = [FONT, BOLD, STYLE]
    ranges = []
    for a, b, index in ((0, start, 0), (start, end, 1), (end, total, 0)):
        if b > a:
            ranges.append({"index": index, "range": {"location": a, "length": b - a}})
    ranges.append({"index": 2, "range": {"location": 0, "length": total}})
    return attrs, ranges


def test_append_inherits_formatting_and_keeps_ranges():
    text = "hello"
    attrs, ranges = formatted(text, (0, 5))
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "hello world")
    assert new == "hello world"
    assert bold_coverage(new, new_attrs, new_ranges) == [True] * 11
    # single continuous coverage after merging
    bold_ranges = [
        entry["range"]
        for entry in new_ranges
        if new_attrs[entry["index"]]["type"] == "font"
        and new_attrs[entry["index"]]["value"].get("bold")
    ]
    assert bold_ranges == [{"location": 0, "length": 11}]


def test_replace_word_inherits_removed_formatting():
    text = "x bold y"
    attrs, ranges = formatted(text, (2, 6))
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "x stronger y")
    assert new == "x stronger y"
    # "stronger" is bold like the replaced word, surrounding text is not
    assert bold_coverage(new, new_attrs, new_ranges) == [
        False,
        False,
        True,
        True,
        True,
        True,
        True,
        True,
        True,
        True,
        False,
        False,
    ]


def test_delete_inside_format_shrinks_range():
    text = "abcdef"
    attrs, ranges = formatted(text, (1, 5))
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "adef")
    assert new == "adef"
    assert bold_coverage(new, new_attrs, new_ranges) == [False, True, True, False]


def test_delete_across_boundary_clips_range():
    text = "abcdef"
    attrs, ranges = formatted(text, (2, 4))
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "af")
    assert new == "af"
    assert bold_coverage(new, new_attrs, new_ranges) == [False, False]
    for entry in new_ranges:
        rng = entry["range"]
        assert rng["location"] + rng["length"] <= utf16_len(new)


def test_insert_at_format_boundary_splits_coverage():
    text = "aabb"
    attrs, ranges = formatted(text, (0, 2))
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "aaXXbb")
    # inserted at probe position inside the bold region: bold continues
    assert new == "aaXXbb"
    assert bold_coverage(new, new_attrs, new_ranges) == [
        True,
        True,
        True,
        True,
        False,
        False,
    ]


def test_full_replacement_keeps_uniform_formatting():
    text = "old text"
    attrs, ranges = formatted(text, (0, 8))
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "completely new")
    assert new == "completely new"
    assert bold_coverage(new, new_attrs, new_ranges) == [True] * utf16_len(new)


def test_unchanged_text_is_a_noop():
    text = "same"
    attrs, ranges = formatted(text, (0, 4))
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "same")
    assert (new, new_attrs, new_ranges) == (text, attrs, ranges)


def test_astral_characters_use_utf16_units():
    text = "a🎉b"
    attrs, ranges = formatted(text, (1, 3))  # the emoji is two UTF-16 units
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "a🎉🎉b")
    assert new == "a🎉🎉b"
    assert bold_coverage(new, new_attrs, new_ranges) == [
        False,
        True,
        True,
        True,
        True,
        False,
    ]
    for entry in new_ranges:
        rng = entry["range"]
        assert rng["location"] + rng["length"] <= utf16_len(new)


def test_empty_result_and_ranges_stay_valid():
    text = "abc"
    attrs, ranges = formatted(text, (0, 3))
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "")
    assert new == ""
    assert new_ranges == []


def test_pack_merges_adjacent_and_drops_unreferenced():
    attrs, ranges = pack(
        [FONT, RED],
        [
            {"index": 0, "range": {"location": 0, "length": 2}},
            {"index": 0, "range": {"location": 2, "length": 3}},
        ],
    )
    assert attrs == [FONT]
    assert ranges == [{"index": 0, "range": {"location": 0, "length": 5}}]


def make_archive(body, **extras):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, value in {"header": HEADER, "body": body, "version": 4}.items():
            archive.writestr(name, json.dumps(value))
        for name, content in extras.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def empty_note():
    return {
        "format": "note",
        "version": "3.15.0.0",
        "data": {"frames": [], "tree_states": [], "connections": []},
    }


def read_frame(payload, card_id):
    with zipfile.ZipFile(io.BytesIO(payload.content)) as archive:
        body = json.loads(archive.read("body"))
    return next(frame for frame in body["data"]["frames"] if frame["id"] == card_id)


def add_card(text):
    payload, version, assets = add_text_card(
        make_archive(empty_note()),
        text,
        author_id=2,
        author_name="Unit User",
        device_id="device",
    )
    with zipfile.ZipFile(io.BytesIO(payload.content)) as archive:
        body = json.loads(archive.read("body"))
    return payload.content, body["data"]["frames"][0]["id"]


def test_set_card_text_updates_archive_in_one_revision():
    archive, card_id = add_card("before")
    payload, version, assets = set_card_text(
        archive, card_id, "before and after", updater_id=2, device_id="device"
    )
    assert version == 6
    title = read_frame(payload, card_id)["gadgets"]["title"]
    assert title["text"] == "before and after"
    total = utf16_len("before and after")
    for entry in title["attribute_ranges"]:
        rng = entry["range"]
        assert 0 <= rng["location"]
        assert rng["location"] + rng["length"] <= total
    # the inserted part inherited the card's formatting
    assert {attr["type"] for attr in title["attributes"]} >= {
        "font",
        "foreground_color",
    }


def test_set_card_text_rejects_invalid_input():
    archive, card_id = add_card("text")
    with pytest.raises(ValueError, match="unchanged"):
        set_card_text(archive, card_id, "text", updater_id=2, device_id="device")
    with pytest.raises(ValueError, match="exactly one"):
        set_card_text(archive, "missing", "new", updater_id=2, device_id="device")
    payload, _, _ = add_text_card(
        make_archive(empty_note()), "x", author_id=2, author_name="U", device_id="d"
    )
    with zipfile.ZipFile(io.BytesIO(payload.content)) as data:
        body = json.loads(data.read("body"))
    body["data"]["frames"][0]["gadgets"] = {}
    broken = make_archive(body)
    card = body["data"]["frames"][0]["id"]
    with pytest.raises(ProtocolError, match="no editable text"):
        set_card_text(broken, card, "new", updater_id=2, device_id="device")


def test_separated_edits_keep_middle_formatting():
    text = "A bbb C"
    attrs, ranges = formatted(text, (2, 5))
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "X bbb Y")
    assert new == "X bbb Y"
    # the bold middle is untouched by the edits at both ends
    assert bold_coverage(new, new_attrs, new_ranges) == [
        False,
        False,
        True,
        True,
        True,
        False,
        False,
    ]


def test_separated_edits_keep_middle_color():
    text = "a RED z"
    total = utf16_len(text)
    attrs = [FONT, RED, STYLE]
    ranges = [
        {"index": 0, "range": {"location": 0, "length": total}},
        {"index": 1, "range": {"location": 2, "length": 3}},
        {"index": 2, "range": {"location": 0, "length": total}},
    ]
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "b RED y")
    assert new == "b RED y"
    red = []
    for position in range(utf16_len(new)):
        hit = False
        for entry in new_ranges:
            rng = entry["range"]
            attr = new_attrs[entry["index"]]
            if (
                attr["type"] == "foreground_color"
                and rng["location"] <= position < rng["location"] + rng["length"]
            ):
                hit = True
        red.append(hit)
    assert red == [False, False, True, True, True, False, False]


def test_digit_replacement_keeps_bold_on_replaced_digit():
    text = "100円"
    attrs, ranges = formatted(text, (1, 2))
    new, new_attrs, new_ranges = replace_text(text, attrs, ranges, "110円")
    assert new == "110円"
    # the bold second digit was replaced, so bold covers the replacement and
    # must not leak onto the untouched third digit
    assert bold_coverage(new, new_attrs, new_ranges) == [False, True, False, False]


def test_long_repetitive_text_append_is_fast():
    text = "あいうえお。" * 1280  # ~7,700 characters of repetitive text
    attrs, ranges = formatted(text, (0, len(text)))
    start = time.monotonic()
    new, _, new_ranges = replace_text(text, attrs, ranges, text + "、")
    elapsed = time.monotonic() - start
    assert new == text + "、"
    assert elapsed < 1.0
