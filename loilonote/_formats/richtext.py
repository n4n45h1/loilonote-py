"""Range arithmetic for the title gadget's attributed text.

Positions and lengths are UTF-16 code units, matching the web client's
JavaScript strings. The remove/insert/pack semantics are a port of the
client's rich text model so edited cards keep the same shape the official
client would produce.
"""

from __future__ import annotations

import json
from copy import deepcopy
from typing import Any

TYPING_TYPES = ("font", "paragraph_style", "foreground_color", "language")


def utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _intersect(window: dict[str, int], rng: dict[str, int]) -> dict[str, int] | None:
    window_end = window["location"] + window["length"]
    range_end = rng["location"] + rng["length"]
    end = min(window_end, range_end)
    if rng["location"] <= window["location"] < range_end:
        return {"location": window["location"], "length": end - window["location"]}
    if window["location"] <= rng["location"] < window_end:
        return {"location": rng["location"], "length": end - rng["location"]}
    return None


def _contains(rng: dict[str, int], position: int) -> bool:
    return rng["location"] <= position < rng["location"] + rng["length"]


def _substr_ranges(
    ranges: list[dict[str, Any]], location: int, length: int
) -> list[dict[str, Any]]:
    window = {"location": location, "length": length}
    out = []
    for entry in ranges:
        piece = _intersect(window, entry["range"])
        if piece is None or piece["length"] < 1:
            continue
        out.append(
            {
                "index": entry["index"],
                "range": {
                    "location": piece["location"] - location,
                    "length": piece["length"],
                },
            }
        )
    return out


def remove_range(
    ranges: list[dict[str, Any]], total: int, location: int, length: int
) -> list[dict[str, Any]]:
    """Port of the client's remove(): delete [location, location+length)."""
    if total <= location:
        return [
            {"index": entry["index"], "range": dict(entry["range"])} for entry in ranges
        ]
    start = location
    end = min(total, location + length)
    out = []
    for entry in ranges:
        rng = entry["range"]
        c, d = rng["location"], rng["location"] + rng["length"]
        if start <= c and d <= end:
            continue
        if c < start and end <= d:
            new = {"location": c, "length": d - c - (end - start)}
        elif start <= c < end:
            new = {"location": start, "length": d - end}
        elif start < d <= end:
            new = {"location": c, "length": start - c}
        elif end <= c:
            new = {"location": c - (end - start), "length": d - c}
        else:
            new = dict(rng)
        out.append({"index": entry["index"], "range": new})
    return out


def insert_ranges(
    ranges: list[dict[str, Any]],
    total: int,
    location: int,
    insert_length: int,
    inserted: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Port of the client's insert() range movement.

    Ranges before the insertion point stay, ranges after it shift by
    ``insert_length``, and ranges spanning it are split at the boundary.
    ``inserted`` carries the inserted text's own ranges (already based at
    the insertion point); the result order is prefix, inserted, suffix,
    matching the client's append sequence.
    """
    prefix = _substr_ranges(ranges, 0, location)
    suffix = _substr_ranges(ranges, location, total - location)
    out = list(prefix)
    out.extend(inserted or [])
    for entry in suffix:
        out.append(
            {
                "index": entry["index"],
                "range": {
                    "location": entry["range"]["location"] + location + insert_length,
                    "length": entry["range"]["length"],
                },
            }
        )
    return out


def _drop_unreferenced(
    attributes: list[Any], ranges: list[dict[str, Any]]
) -> tuple[list[Any], list[dict[str, Any]]]:
    """Port of the client's normalization: drop unreferenced attributes."""
    attrs = list(attributes)
    result = list(ranges)
    for index in range(len(attrs) - 1, -1, -1):
        if any(entry["index"] == index for entry in result):
            continue
        attrs.pop(index)
        result = [
            {
                "index": entry["index"] - 1
                if entry["index"] > index
                else entry["index"],
                "range": entry["range"],
            }
            for entry in result
        ]
    return attrs, result


def pack(
    attributes: list[Any], ranges: list[dict[str, Any]]
) -> tuple[list[Any], list[dict[str, Any]]]:
    """Port of the client's pack(): dedupe attributes, merge adjacent ranges.

    Attributes are reordered by first range reference and unreferenced ones
    are dropped, exactly like the client.
    """
    keys = [json.dumps(attr, sort_keys=True, ensure_ascii=False) for attr in attributes]
    canonical: dict[str, int] = {}
    deduped: list[Any] = []
    out: list[dict[str, Any]] = []
    for entry in ranges:
        key = keys[entry["index"]]
        if key not in canonical:
            canonical[key] = len(deduped)
            deduped.append(attributes[entry["index"]])
        out.append({"index": canonical[key], "range": dict(entry["range"])})

    i = 0
    while i < len(out) - 1:
        current = out[i]
        j = i + 1
        while j < len(out):
            other = out[j]
            if other["index"] != current["index"]:
                j += 1
                continue
            c_end = current["range"]["location"] + current["range"]["length"]
            o_end = other["range"]["location"] + other["range"]["length"]
            if c_end == other["range"]["location"]:
                current["range"] = {
                    "location": current["range"]["location"],
                    "length": current["range"]["length"] + other["range"]["length"],
                }
                out.pop(j)
            elif o_end == current["range"]["location"]:
                current["range"] = {
                    "location": other["range"]["location"],
                    "length": current["range"]["length"] + other["range"]["length"],
                }
                out.pop(j)
            else:
                j += 1
        i += 1
    return deduped, out


def _diff(text: str, new_text: str) -> tuple[int, int]:
    """Common prefix/suffix lengths in Python code points."""
    limit = min(len(text), len(new_text))
    prefix = 0
    while prefix < limit and text[prefix] == new_text[prefix]:
        prefix += 1
    suffix = 0
    while (
        suffix < limit - prefix
        and text[len(text) - 1 - suffix] == new_text[len(new_text) - 1 - suffix]
    ):
        suffix += 1
    return prefix, suffix


def replace_text(
    text: str,
    attributes: list[dict[str, Any]],
    ranges: list[dict[str, Any]],
    new_text: str,
    *,
    default_attributes: list[dict[str, Any]] | None = None,
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
    """Replace ``text`` with ``new_text`` preserving formatting.

    Applies the minimal prefix/suffix diff with the client's remove+insert
    semantics; inserted text inherits the typing attributes at the insertion
    point, falling back to ``default_attributes``. The result text always
    equals ``new_text`` exactly; ranges only control formatting.
    """
    if text == new_text:
        return text, deepcopy(attributes), deepcopy(ranges)
    prefix, suffix = _diff(text, new_text)

    tail_start = len(text) - suffix if suffix else len(text)
    inserted_end = len(new_text) - suffix if suffix else len(new_text)
    inserted = new_text[prefix:inserted_end]

    start = utf16_len(text[:prefix])
    remove_end = utf16_len(text[:tail_start])
    insert_len = utf16_len(inserted)
    total = utf16_len(text)

    attrs = deepcopy(attributes)
    rngs = [
        {"index": entry["index"], "range": dict(entry["range"])} for entry in ranges
    ]

    typing: list[dict[str, Any]] = []
    removing = remove_end > start
    if removing and start < total:
        probe = start
    elif start > 0:
        probe = start - 1
    else:
        probe = 0
    if total:
        seen = set()
        for entry in rngs:
            attr = attrs[entry["index"]]
            if (
                attr["type"] in TYPING_TYPES
                and attr["type"] not in seen
                and _contains(entry["range"], probe)
            ):
                typing.append(deepcopy(attr))
                seen.add(attr["type"])
    if not typing and default_attributes:
        typing = deepcopy(default_attributes)

    if remove_end > start:
        rngs = remove_range(rngs, total, start, remove_end - start)
        total -= remove_end - start

    if insert_len:
        base = len(attrs)
        for attr in typing:
            attrs.append(attr)
        inserted_ranges = [
            {
                "index": base + offset,
                "range": {"location": start, "length": insert_len},
            }
            for offset in range(len(typing))
        ]
        rngs = insert_ranges(rngs, total, start, insert_len, inserted_ranges)

    attrs, rngs = pack(attrs, rngs)
    return new_text, attrs, rngs
