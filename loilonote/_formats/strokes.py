"""Write the drawing layer of an ordinary note card."""

import io
import json
import math
import struct
import time
import uuid
import zipfile
from base64 import b64encode
from collections.abc import Iterable
from typing import Literal

from PIL import Image, ImageDraw

from .._internal.client import APIClient
from ..exceptions import ProtocolError
from ..models import Upload
from .note import (
    _argb,
    _asset_ids,
    _find_card,
    _pack_note,
    _read_note,
    _validate_updater,
)

_FULL_RECT = {"x": 0, "y": 0, "width": 1, "height": 1}


def add_stroke(
    client: APIClient,
    archive: bytes,
    card_id: str,
    points: Iterable[tuple[float, float] | tuple[float, float, float]],
    color: str,
    width: float,
    *,
    updater_id: int,
    device_id: str,
    tool: Literal["pencil", "pen", "brush"] = "pencil",
) -> tuple[Upload, int, list[str]]:
    """Upload the new drawing asset; return (data, version, assets) for upload_note.

    Points and widths use drawing-canvas units, not note-desk coordinates.
    Pen and brush points may override width with an (x, y, width) tuple.
    Use only on a current, private note archive. This call does not save the note.
    """
    _validate_updater(updater_id, device_id)
    color = _argb(color)
    packed, vertices = _encode_points(points, width, tool)
    entries, body, header, old_version, _ = _read_note(archive)
    card = _find_card(body, card_id)
    existing = card["gadgets"].get("drawn")
    if existing is None:
        try:
            content = card["content"]
            size = content.get("size") or content["page_size"]
            w, h = _canvas_size(size)
        except (KeyError, TypeError, ValueError):
            raise ProtocolError("Card has no supported drawing canvas") from None
        base_w, base_h = (768, 1024) if h > w else (1024, 768)
        scale = min(base_w / w, base_h / h)
        canvas = {"width": w * scale, "height": h * scale}
        drawing = {
            "format": "drawn",
            "version": "1.3.0.0",
            "data": {"canvas": canvas, "contents": []},
        }
        drawing_entries = {}
        old_thumb = None
    else:
        try:
            asset_id = existing["asset"]["remote_id"]
            canvas = existing["canvas"]
            _canvas_size(canvas)
            rect = existing.get("thumbnailRect") or _FULL_RECT
            if (
                not isinstance(asset_id, str)
                or not asset_id
                or existing.get("extended")
            ):
                raise ValueError
            crop = tuple(rect[key] for key in ("x", "y", "width", "height"))
            if not all(math.isfinite(v) for v in crop) or min(crop[2:]) <= 0:
                raise ValueError
        except (AttributeError, KeyError, TypeError, ValueError):
            raise ProtocolError("Unsupported existing drawing layer") from None
        drawing, drawing_entries = _read_drawing(
            client.download_asset(asset_id), canvas
        )
        old_thumb = (client.get_asset_thumbnail(asset_id, 0, "medium"), crop)

    contents = drawing["data"]["contents"]
    stroke_ids = {stroke["id"] for stroke in contents}
    stroke_id = str(uuid.uuid4())
    while stroke_id in stroke_ids:
        stroke_id = str(uuid.uuid4())
    stroke = {"color": color, "$binary": b64encode(packed).decode("ascii")}
    if tool == "pencil":
        stroke["width"] = width
    contents.append({"type": tool, "id": stroke_id, "data": stroke})
    drawing["data"]["revision"] = f"{time.time_ns() // 1_000_000}-0"
    drawing_entries["data"] = json.dumps(drawing, allow_nan=False).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as updated:
        for name, content in drawing_entries.items():
            updated.writestr(name, content)
    small, medium = _thumbnails(canvas, vertices, color, old_thumb)

    file_id = _upload_file(client, ".lnstroke", "application/zip", buffer.getvalue())
    small_id = _upload_file(client, ".png", "image/png", small)
    medium_id = _upload_file(client, ".png", "image/png", medium)
    asset_id = client.create_asset(
        generic_file_id=file_id,
        page_count=1,
        metadata=[{}],
        thumbnails=[{"index": 0, "small": small_id, "medium": medium_id}],
    )
    if not isinstance(asset_id, str) or not asset_id:
        raise ProtocolError("Drawing asset response is missing a remote ID")
    gadget = dict(existing or {})
    gadget.update(
        canvas=canvas,
        thumbnailRect=dict(_FULL_RECT),
        features=gadget.get("features", []),
        asset={"remote_id": asset_id},
    )
    card["gadgets"]["drawn"] = gadget
    asset_ids = sorted(set(_asset_ids(body["data"])))
    return _pack_note(
        entries, body, header, old_version, asset_ids, updater_id, device_id
    )


def _canvas_size(canvas):
    size = canvas["width"], canvas["height"]
    if not all(math.isfinite(v) and v > 0 for v in size):
        raise ValueError("Invalid drawing canvas")
    return size


def _encode_points(points, width, tool):
    if tool not in {"pencil", "pen", "brush"}:
        raise ValueError("Tool must be pencil, pen or brush")
    if not math.isfinite(width) or width <= 0:
        raise ValueError("Stroke width must be finite and positive")
    packed = bytearray()
    vertices = []
    for point in points:
        if len(point) == 2:
            x, y = point
            w = width
        elif len(point) == 3 and tool != "pencil":
            x, y, w = point
        else:
            raise ValueError("Use (x, y), or (x, y, width) for pen and brush")
        if not all(map(math.isfinite, (x, y, w))) or w <= 0:
            raise ValueError("Stroke coordinates must be finite and widths positive")
        try:
            packed.extend(
                struct.pack("<ff", x, y)
                if tool == "pencil"
                else struct.pack("<fff", x, y, w)
            )
        except OverflowError:
            raise ValueError(
                "Stroke coordinates and encoded widths must fit float32"
            ) from None
        vertices.append((x, y, w))
    if not vertices:
        raise ValueError("A stroke needs at least one point")
    return packed, vertices


def _read_drawing(raw, canvas):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as source:
            names = source.namelist()
            if len(names) != len(set(names)):
                raise ValueError
            entries = {name: source.read(name) for name in names}
        drawing = json.loads(entries["data"])
        data = drawing["data"]
        if (
            drawing["format"] != "drawn"
            or drawing["version"] != "1.3.0.0"
            or _canvas_size(data["canvas"]) != _canvas_size(canvas)
            or not isinstance(data["contents"], list)
            or not all(isinstance(stroke["id"], str) for stroke in data["contents"])
        ):
            raise ValueError
    except (KeyError, TypeError, ValueError, zipfile.BadZipFile):
        raise ProtocolError("Unsupported or invalid drawing archive") from None
    return drawing, entries


def _thumbnails(canvas, vertices, color, old_thumb):
    w, h = _canvas_size(canvas)
    scale = min(640 / w, 480 / h)
    size = max(1, round(w * scale)), max(1, round(h * scale))
    image = Image.new("RGBA", size)
    if old_thumb is not None:
        png, (x, y, width, height) = old_thumb
        left, top = round(x * size[0]), round(y * size[1])
        right, bottom = round((x + width) * size[0]), round((y + height) * size[1])
        # Sample the old preview in its original crop without enlarging the allocation.
        try:
            with Image.open(io.BytesIO(png)) as old:
                sx, sy = (
                    old.width / max(1, right - left),
                    old.height / max(1, bottom - top),
                )
                image = old.convert("RGBA").transform(
                    size,
                    Image.Transform.AFFINE,
                    (sx, 0, -left * sx, 0, sy, -top * sy),
                    resample=Image.Resampling.BILINEAR,
                )
        except (OSError, ValueError):
            raise ProtocolError("Invalid drawing thumbnail") from None

    alpha, red, green, blue = bytes.fromhex(color[1:])
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    previous = None
    for x, y, width in vertices:
        x, y, radius = x * scale, y * scale, max(0.5, width * scale / 2)
        if previous is not None:
            px, py, pr = previous
            distance = math.hypot(x - px, y - py)
            if distance:
                nx, ny = (py - y) / distance, (x - px) / distance
                draw.polygon(
                    [
                        (px + nx * pr, py + ny * pr),
                        (x + nx * radius, y + ny * radius),
                        (x - nx * radius, y - ny * radius),
                        (px - nx * pr, py - ny * pr),
                    ],
                    fill=alpha,
                )
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=alpha)
        previous = x, y, radius
    overlay = Image.new("RGBA", size, (red, green, blue, 0))
    overlay.putalpha(mask)
    image.alpha_composite(overlay)
    small = image.copy()
    small.thumbnail((100, 75), Image.Resampling.LANCZOS)
    return _png(small), _png(image)


def _png(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _upload_file(client, extension, content_type, content):
    result = client.upload_generic_file(
        extension=extension, content_type=content_type, content=content
    )
    file_id = result.get("id") if isinstance(result, dict) else None
    if type(file_id) not in (str, int) or not file_id:
        raise ProtocolError("Generic file upload response is missing an ID")
    return file_id
