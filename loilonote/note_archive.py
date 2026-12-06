"""Helpers for ordinary, non-shared LoiLoNote archives."""

import io
import json
import math
import uuid
import zipfile

from .errors import ProtocolError
from .models import Upload


def add_text_card(
    archive: bytes,
    text: str,
    *,
    author_id: int,
    author_name: str,
    device_id: str,
    position: tuple[float, float] | None = None,
) -> tuple[Upload, int, list[str]]:
    """Return (data, version, assets) for upload_note without sending any requests."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Card text must not be blank")
    if type(author_id) is not int or author_id <= 0 or not author_name or not device_id:
        raise ValueError("Card author and updater device are required")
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
        card_ids = {frame["id"] for frame in frames}
        asset_ids = sorted(set(_asset_ids(data)))
        if position is None:
            right = max(
                (
                    f["metadata"]["position"]["left"]
                    + f["metadata"]["layout_size"]["width"]
                    for f in frames
                ),
                default=-24,
            )
            position = (right + 24, 0)
    except (AttributeError, KeyError, TypeError, ValueError, zipfile.BadZipFile):
        raise ProtocolError(
            "Unsupported or invalid private LoiLo note archive"
        ) from None

    left, top = position
    if not math.isfinite(left) or not math.isfinite(top):
        raise ValueError("Card coordinates must be finite")
    card_id = str(uuid.uuid4())
    while card_id in card_ids:
        card_id = str(uuid.uuid4())
    frames.append(_text_frame(card_id, text, author_id, author_name, left, top))
    tree.append({"id": card_id, "children": []})
    header["updater"] = {"id": author_id, "device_id": device_id}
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
        sources = [gadgets.get(key) for key in ("drawn", "annotations", "naration")]
        if frame["type"] in {"pdf", "picture", "video", "audio", "web", "map"}:
            sources.append(content)
        if frame["type"] == "picture":
            rotated = content.get("rotated_image_archive") or {}
            sources.extend(rotated.get(angle) for angle in ("0", "90", "180", "270"))
        for source in sources:
            asset = (source or {}).get("asset") or {}
            if isinstance(asset.get("remote_id"), str) and asset["remote_id"]:
                yield asset["remote_id"]
    for annotation in data.get("annotations", []):
        yield from _asset_ids(annotation["data"])


def _text_frame(card_id, text, author_id, author_name, left, top):
    font_size = 30
    foreground = "#FF000000"
    attributes = [
        {"type": "font", "value": {"bold": False, "size": font_size}},
        {"type": "foreground_color", "value": foreground},
        {"type": "paragraph_style", "value": {"line_spacing": 0}},
    ]
    utf16_length = len(text.encode("utf-16-le")) // 2
    return {
        "id": card_id,
        "type": "title",
        "metadata": {
            "position": {"left": left, "top": top},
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
                "attribute_ranges": [
                    {"index": i, "range": {"location": 0, "length": utf16_length}}
                    for i in range(len(attributes))
                ],
                "enable_hanging_punctuation": True,
            },
        },
    }
