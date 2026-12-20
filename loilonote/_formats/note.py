"""Helpers for ordinary, non-shared LoiLoNote archives."""

import io
import json
import math
import re
import uuid
import zipfile

from ..exceptions import ProtocolError
from ..models import Upload
from .richtext import replace_text


def empty_archive(*, user_id: int, device_id: str) -> bytes:
    """Build the smallest archive the official web client can open.

    Real notes carry ``metadata.created_by`` in the body and ``updater`` in
    the header; without them the web client fails with "Failed to open Note".
    """
    body = {
        "format": "note",
        "version": "3.15.0.0",
        "data": {
            "frames": [],
            "tree_states": [],
            "connections": [],
            "metadata": {"created_by": "ipad"},
            "favorite_items": [],
            "fold_states": [],
            "group_states": [],
            "pinned_items": [],
        },
        "features": ["sheet", "hangingPunctuation"],
    }
    header = {
        "format": "note",
        "format_version": "3.15.0.0",
        "updater": {"id": user_id, "device_id": device_id},
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("body", json.dumps(body))
        out.writestr("header", json.dumps(header))
        out.writestr("version", "1")
    return output.getvalue()


def add_text_card(
    archive: bytes,
    text: str,
    *,
    author_id: int,
    author_name: str,
    device_id: str,
    position: tuple[float, float] | None = None,
    font_size: float = 30,
    text_color: str = "#FF000000",
    bold_spans: list[tuple[int, int]] | None = None,
) -> tuple[Upload, int, list[str]]:
    """Return (data, version, assets) for upload_note without sending any requests."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Card text must not be blank")
    if not author_name:
        raise ValueError("Card author name is required")
    _validate_updater(author_id, device_id)
    if not math.isfinite(font_size) or font_size <= 0:
        raise ValueError("Font size must be finite and positive")
    foreground = _argb(text_color)
    entries, body, header, old_version, asset_ids = _read_note(archive)
    data = body["data"]
    frames, tree = data["frames"], data["tree_states"]
    if position is None:
        try:
            right = max(
                (
                    f["metadata"]["position"]["left"]
                    + f["metadata"]["layout_size"]["width"]
                    for f in frames
                ),
                default=-24,
            )
        except (KeyError, TypeError):
            raise ProtocolError("Invalid card layout") from None
        position = (right + 24, 0)
    coordinates = _position(position)

    card_ids = {frame["id"] for frame in frames}
    card_id = str(uuid.uuid4())
    while card_id in card_ids:
        card_id = str(uuid.uuid4())
    frames.append(
        _text_frame(
            card_id,
            text,
            author_id,
            author_name,
            coordinates,
            font_size,
            foreground,
            bold_spans=bold_spans,
        )
    )
    tree.append({"id": card_id, "children": []})
    return _pack_note(
        entries, body, header, old_version, asset_ids, author_id, device_id
    )


def edit_card(
    archive: bytes,
    card_id: str,
    *,
    updater_id: int,
    device_id: str,
    background_color: str | None = None,
    position: tuple[float, float] | None = None,
) -> tuple[Upload, int, list[str]]:
    """Change a card's background and/or center position in one offline revision."""
    _validate_updater(updater_id, device_id)
    if background_color is None and position is None:
        raise ValueError("Specify a background color or position")
    color = None if background_color is None else _argb(background_color)
    coordinates = None if position is None else _position(position)
    entries, body, header, old_version, asset_ids = _read_note(archive)
    card = _find_card(body, card_id)
    try:
        if color is not None:
            card["content"]["backcolor"] = color
        if coordinates is not None:
            card["metadata"]["position"].update(coordinates)
    except (AttributeError, KeyError, TypeError):
        raise ProtocolError("Invalid card content or layout") from None
    return _pack_note(
        entries, body, header, old_version, asset_ids, updater_id, device_id
    )


def set_card_text(
    archive: bytes,
    card_id: str,
    text: str,
    *,
    updater_id: int,
    device_id: str,
) -> tuple[Upload, int, list[str]]:
    """Replace a text card's body in one offline revision, keeping formatting.

    The edit applies the minimal prefix/suffix diff with the web client's
    remove/insert range semantics, so formatting outside the changed part is
    preserved and inserted text inherits the formatting at the edit point.
    """
    _validate_updater(updater_id, device_id)
    if not isinstance(text, str):
        raise ValueError("Card text must be a string")
    entries, body, header, old_version, asset_ids = _read_note(archive)
    card = _find_card(body, card_id)
    try:
        title = card["gadgets"]["title"]
        old_text = title["text"]
        if not isinstance(old_text, str):
            raise TypeError
    except (AttributeError, KeyError, TypeError):
        raise ProtocolError("Card has no editable text") from None
    if text == old_text:
        raise ValueError("Card text is unchanged")
    defaults = [
        {"type": "font", "value": {"bold": False, "size": title.get("font_size", 30)}},
        {"type": "paragraph_style", "value": {"line_spacing": 0}},
        {"type": "foreground_color", "value": title.get("forecolor", "#FF000000")},
    ]
    new_text, attributes, ranges = replace_text(
        old_text,
        title.get("attributes") or [],
        title.get("attribute_ranges") or [],
        text,
        default_attributes=defaults,
    )
    title["text"] = new_text
    title["attributes"] = attributes
    title["attribute_ranges"] = ranges
    return _pack_note(
        entries, body, header, old_version, asset_ids, updater_id, device_id
    )


def _validate_updater(user_id, device_id):
    if type(user_id) is not int or user_id <= 0 or not device_id:
        raise ValueError("Updater ID and device are required")


def _find_card(body, card_id):
    matches = [frame for frame in body["data"]["frames"] if frame["id"] == card_id]
    if len(matches) != 1:
        raise ValueError("Card ID must match exactly one frame")
    return matches[0]


def _argb(color):
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{8}", color):
        raise ValueError("Color must be #AARRGGBB")
    return color.upper()


def _position(position):
    left, top = position
    if not math.isfinite(left) or not math.isfinite(top):
        raise ValueError("Card coordinates must be finite")
    return {"left": left, "top": top}


def _read_note(archive):
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as source:
            names = source.namelist()
            if len(set(names)) != len(names) or "share_metadata" in names:
                raise ValueError("Unsupported archive members")
            entries = {name: source.read(name) for name in names}
        body = json.loads(entries["body"])
        header = json.loads(entries["header"])
        old_version = json.loads(entries["version"])
        if (
            body["format"] != "note"
            or header["format"] != "note"
            or body["version"] != "3.15.0.0"
            or header["format_version"] != body["version"]
            or type(old_version) is not int
            or old_version < 1
        ):
            raise ValueError("Unsupported note format")
        data = body["data"]
        frames = data["frames"]
        tree = data["tree_states"]
        if not isinstance(frames, list) or not isinstance(tree, list):
            raise ValueError("Invalid note frames")
        if any(not isinstance(frame["id"], str) for frame in frames):
            raise ValueError("Invalid card ID")
        asset_ids = sorted(set(_asset_ids(data)))
    except (AttributeError, KeyError, TypeError, ValueError, zipfile.BadZipFile):
        raise ProtocolError(
            "Unsupported or invalid private LoiLo note archive"
        ) from None

    return entries, body, header, old_version, asset_ids


def _pack_note(entries, body, header, old_version, asset_ids, updater_id, device_id):
    header["updater"] = {"id": updater_id, "device_id": device_id}
    version = old_version + 1
    for name, value in (("body", body), ("header", header), ("version", version)):
        entries[name] = json.dumps(value, ensure_ascii=False, allow_nan=False).encode()
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as updated:
        for name, content in entries.items():
            updated.writestr(name, content)
    return (
        Upload("note.lnnote", output.getvalue(), "application/zip"),
        version,
        asset_ids,
    )


def _asset_ids(data):
    for frame in data["frames"]:
        content, gadgets = frame["content"], frame["gadgets"]
        sources = [
            gadgets.get(key) for key in ("drawn", "annotations", "naration", "bgm")
        ]
        if frame["type"] in {"pdf", "picture", "video", "audio", "web", "map"}:
            sources.append(content)
        if frame["type"] == "picture":
            rotated = content.get("rotated_image_archive") or {}
            for angle in ("0", "90", "180", "270"):
                image = rotated.get(angle) or {}
                if isinstance(image.get("remote_id"), str) and image["remote_id"]:
                    yield image["remote_id"]
                sources.append(image)
        for source in sources:
            asset = (source or {}).get("asset") or {}
            if isinstance(asset.get("remote_id"), str) and asset["remote_id"]:
                yield asset["remote_id"]
    for annotation in data.get("annotations", []):
        yield from _asset_ids(annotation["data"])


def _merge_spans(
    text: str, spans: list[tuple[int, int]]
) -> list[tuple[int, int, bool]]:
    """Split text into (start, end, bold) segments in Python indices."""
    points = sorted({0, len(text)} | {p for span in spans for p in span})
    segments = []
    for start, end in zip(points, points[1:]):
        bold = any(start >= s and end <= e for s, e in spans)
        segments.append((start, end, bold))
    return segments


def _text_frame(
    card_id,
    text,
    author_id,
    author_name,
    coordinates,
    font_size,
    foreground,
    bold_spans=None,
):
    attributes = [
        {"type": "font", "value": {"bold": False, "size": font_size}},
        {"type": "foreground_color", "value": foreground},
        {"type": "paragraph_style", "value": {"line_spacing": 0}},
    ]
    utf16_length = len(text.encode("utf-16-le")) // 2
    if bold_spans:
        bold_index = len(attributes)
        attributes.append({"type": "font", "value": {"bold": True, "size": font_size}})
        attribute_ranges = []
        for start, end, bold in _merge_spans(text, bold_spans):
            location = len(text[:start].encode("utf-16-le")) // 2
            length = len(text[start:end].encode("utf-16-le")) // 2
            if length < 1:
                continue
            attribute_ranges.append(
                {
                    "index": bold_index if bold else 0,
                    "range": {"location": location, "length": length},
                }
            )
        for index in (1, 2):
            attribute_ranges.append(
                {"index": index, "range": {"location": 0, "length": utf16_length}}
            )
    else:
        attribute_ranges = [
            {"index": i, "range": {"location": 0, "length": utf16_length}}
            for i in range(len(attributes))
        ]
    return {
        "id": card_id,
        "type": "title",
        "metadata": {
            "position": coordinates,
            "layout_size": {"width": 160, "height": 120},
            "author": {"id": author_id, "name": author_name},
            "duration": 5,
            "unlimited_recording_time": True,
        },
        "content": {
            "backcolor": "#FFFFFFFF",
            "size": {"width": 1024, "height": 768},
            "margins": dict.fromkeys(("left", "right", "top", "bottom"), 0),
        },
        "gadgets": {
            "title": {
                "text": text,
                "forecolor": foreground,
                "vertical": False,
                "h_alignment": "left",
                "v_alignment": "middle",
                "font_size": font_size,
                "attributes": attributes,
                "attribute_ranges": attribute_ranges,
                "enable_hanging_punctuation": True,
            },
        },
    }
