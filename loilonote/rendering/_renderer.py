"""Render ordinary note archives without the Web client."""

import io
import math
import shutil
import struct
import subprocess
from base64 import b64decode
from collections.abc import Iterable, Mapping
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from .._formats.note import _read_note
from .._formats.strokes import _read_drawing
from .._internal.client import APIClient
from ..exceptions import APIError

_RESAMPLE = Image.Resampling.LANCZOS


def render_card(
    archive: bytes,
    card_id: str,
    client: APIClient | None = None,
    *,
    assets: Mapping[str, bytes] | None = None,
    font_path: str | Path | None = None,
    max_size: int = 1024,
) -> Image.Image:
    """Render a card and its visible children to an RGBA Pillow image."""
    renderer = _Renderer(archive, client, assets, font_path, max_size)
    return renderer.card(card_id)


def render_note(
    archive: bytes,
    client: APIClient | None = None,
    *,
    assets: Mapping[str, bytes] | None = None,
    font_path: str | Path | None = None,
    max_size: int = 1600,
) -> Image.Image:
    """Render the note desk, preserving relative positions and connections."""
    renderer = _Renderer(archive, client, assets, font_path, max_size)
    return renderer.desk()


def render_note_pdf(
    archive: bytes,
    client: APIClient | None = None,
    *,
    card_ids: Iterable[str] | None = None,
    assets: Mapping[str, bytes] | None = None,
    font_path: str | Path | None = None,
    max_size: int = 1024,
) -> bytes:
    """Return a raster PDF with one page per supplied card or top-level card."""
    renderer = _Renderer(archive, client, assets, font_path, max_size)
    pages = [
        _opaque(renderer.card(i))
        for i in (renderer.roots if card_ids is None else card_ids)
    ]
    if not pages:
        raise ValueError("There are no cards to export")
    result = io.BytesIO()
    pages[0].save(result, "PDF", save_all=True, append_images=pages[1:], resolution=120)
    return result.getvalue()


class _Renderer:
    def __init__(self, archive, client, assets, font_path, max_size):
        if type(max_size) is not int or not 1 <= max_size <= 8192:
            raise ValueError("max_size must be an integer from 1 to 8192")
        _, body, _, _, _ = _read_note(archive)
        data = body["data"]
        self.frames = {f["id"]: f for f in data["frames"]}
        self.children = {}
        self.roots = self._index(data["tree_states"], set())
        self.roots.extend(i for i in self.frames if i not in self.children)
        self.edges = data.get("connections", [])
        self.client = client
        self.assets = assets or {}
        self.font_path = str(font_path) if font_path is not None else None
        self.max_size = max_size
        self.cache = {}

    def _index(self, nodes, seen):
        ids = []
        for node in nodes:
            card_id = node["id"]
            if card_id in seen:
                raise ValueError("Duplicate card in note tree")
            seen.add(card_id)
            if card_id in self.frames:
                ids.append(card_id)
                self.children[card_id] = self._index(node.get("children", []), seen)
        return ids

    def card(self, card_id):
        if card_id not in self.frames:
            raise ValueError("Unknown card ID")
        width, height = _canvas(self.frames[card_id])
        scale = self.max_size / max(width, height)
        return self._family(card_id, _pixels(width * scale, height * scale))

    def desk(self):
        if not self.roots:
            return Image.new("RGBA", (1, 1), "#26384e")
        boxes = {i: _box(self.frames[i]) for i in self.roots}
        left = min(b[0] for b in boxes.values())
        top = min(b[1] for b in boxes.values())
        right = max(b[2] for b in boxes.values())
        bottom = max(b[3] for b in boxes.values())
        padding = min(24, self.max_size // 8)
        scale = (self.max_size - 2 * padding) / max(right - left, bottom - top)
        image = Image.new(
            "RGBA",
            _pixels(
                (right - left) * scale + 2 * padding,
                (bottom - top) * scale + 2 * padding,
            ),
            "#26384e",
        )
        self._children(
            image, boxes, left - padding / scale, top - padding / scale, scale, scale
        )
        return image

    def _family(self, card_id, size):
        frame = self.frames[card_id]
        content, gadgets = frame["content"], frame["gadgets"]
        kind = frame["type"]
        image = Image.new("RGBA", size, _rgba(content.get("backcolor"), "#FFFFFFFF"))
        canvas = _canvas(frame)
        margins = content.get("margins") or {}
        sx, sy = size[0] / canvas[0], size[1] / canvas[1]
        x, y = round(_margin(margins, "left") * sx), round(_margin(margins, "top") * sy)
        w, h = _pixels(
            size[0] - x - _margin(margins, "right") * sx,
            size[1] - y - _margin(margins, "bottom") * sy,
        )
        if kind != "title":
            raw = self._asset(
                content.get("asset"),
                thumbnail=kind != "picture",
                page_index=content.get("page_index", 0) if kind == "pdf" else 0,
            )
            photo = _photo(raw, (w, h)) if raw else None
            if photo is None:
                label = (
                    "Thinking Tool"
                    if content.get("usage") == "thinking_tool"
                    else kind.title()
                )
                _label(image, label, self.font_path)
            else:
                image.alpha_composite(
                    photo, (x + (w - photo.width) // 2, y + (h - photo.height) // 2)
                )
        title = gadgets.get("title") or {}
        if title.get("text"):
            _title(image, title, canvas, self.font_path)
        ink = gadgets.get("drawn")
        if ink:
            raw = self._asset(ink.get("asset"))
            if raw:
                _ink(image, raw, ink)
        children = self.children.get(card_id, [])
        if children:
            left, top, right, bottom = _box(frame)
            self._children(
                image,
                {i: _box(self.frames[i]) for i in children},
                left,
                top,
                size[0] / (right - left),
                size[1] / (bottom - top),
            )
        return image

    def _children(self, image, boxes, left, top, sx, sy):
        positions = {
            i: ((x0 - left) * sx, (y0 - top) * sy, (x1 - left) * sx, (y1 - top) * sy)
            for i, (x0, y0, x1, y1) in boxes.items()
        }
        draw = ImageDraw.Draw(image)
        for edge in self.edges:
            a, b = positions.get(edge["from"]), positions.get(edge["to"])
            if a and b:
                draw.line((*_center(a), *_center(b)), fill="#8ea6bd", width=3)
        for i, (x0, y0, x1, y1) in positions.items():
            if x0 >= image.width or y0 >= image.height or x1 <= 0 or y1 <= 0:
                continue
            w, h = _pixels(x1 - x0, y1 - y0)
            # Bound a child that extends far beyond its parent's viewport.
            if w > image.width * 2 or h > image.height * 2:
                continue
            image.alpha_composite(self._family(i, (w, h)), (round(x0), round(y0)))

    def _asset(self, asset, *, thumbnail=False, page_index=0):
        asset_id = (asset or {}).get("remote_id")
        if not asset_id:
            return None
        if asset_id in self.assets:
            return self.assets[asset_id]
        if self.client is None:
            return None
        key = asset_id, thumbnail, page_index
        if key not in self.cache:
            try:
                self.cache[key] = (
                    self.client.get_asset_thumbnail(asset_id, page_index, "medium")
                    if thumbnail
                    else self.client.download_asset(asset_id)
                )
            except APIError as exc:
                if exc.status_code != 404:
                    raise
                self.cache[key] = None
        return self.cache[key]


def _box(frame):
    meta = frame.get("metadata") or {}
    position = meta.get("position") or {}
    size = meta.get("layout_size") or {}
    x, y = position.get("left", 0), position.get("top", 0)
    w, h = size.get("width", 160), size.get("height", 120)
    if not all(math.isfinite(v) for v in (x, y, w, h)) or min(w, h) <= 0:
        raise ValueError("Invalid desk card geometry")
    return x - w / 2, y - h / 2, x + w / 2, y + h / 2


def _center(box):
    return (box[0] + box[2]) / 2, (box[1] + box[3]) / 2


def _pixels(w, h):
    return max(1, round(w)), max(1, round(h))


def _margin(margins, key):
    value = margins.get(key, 0)
    return max(0, value) if math.isfinite(value) else 0


def _canvas(frame):
    content = frame["content"]
    size = content.get("page_size") or content.get("size") or {}
    w, h = size.get("width", 1024), size.get("height", 768)
    margins = content.get("margins") or {}
    if not all(math.isfinite(a) and a > 0 for a in (w, h)):
        raise ValueError("Invalid card canvas")
    return w + _margin(margins, "left") + _margin(margins, "right"), h + _margin(
        margins, "top"
    ) + _margin(margins, "bottom")


def _rgba(value, default):
    value = (
        value
        if isinstance(value, str) and len(value) == 9 and value.startswith("#")
        else default
    )
    try:
        return tuple(bytes.fromhex(value[3:] + value[1:3]))
    except ValueError:
        return _rgba(default, default)


def _photo(raw, size):
    try:
        with Image.open(io.BytesIO(raw)) as source:
            source.load()
            try:
                oriented = ImageOps.exif_transpose(source)
            except (OSError, SyntaxError, ValueError, struct.error):
                oriented = source
            preview = oriented.convert("RGBA")
        return ImageOps.contain(preview, size, _RESAMPLE)
    except (OSError, Image.DecompressionBombError):
        return None


@lru_cache(maxsize=1)
def _system_font():
    if shutil.which("fc-list"):
        result = subprocess.run(
            ["fc-list", ":lang=ja", "-f", "%{file}\n"],
            capture_output=True,
            text=True,
            check=False,
        )
        candidates = [p for p in result.stdout.splitlines() if Path(p).is_file()]
        if candidates:
            return min(
                candidates,
                key=lambda p: ("jp" not in p.lower(), "regular" not in p.lower(), p),
            )
    for path in (
        "/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc",
        "C:/Windows/Fonts/meiryo.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(path).is_file():
            return path
    return None


@lru_cache(maxsize=128)
def _font(path, size):
    path = path or _system_font()
    if path:
        return ImageFont.truetype(path, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _label(image, label, font_path):
    font = _font(font_path, max(1, min(image.size) // 12))
    ImageDraw.Draw(image).text(
        (image.width / 2, image.height / 2),
        label,
        fill="#66758a",
        font=font,
        anchor="mm",
    )


def _title(image, title, canvas, font_path):
    sx, sy = image.width / canvas[0], image.height / canvas[1]
    scale = min(sx, sy) * math.sqrt(canvas[0] * canvas[1] / (480 * 360))
    size = max(1, min(image.height, round((title.get("font_size") or 30) * scale)))
    font = _font(font_path, size)
    pad = max(1, round(20 * scale))
    available = max(1, image.width - 2 * pad)
    lines = []
    for paragraph in str(title["text"]).split("\n"):
        line = ""
        width = 0
        for char in paragraph:
            advance = font.getlength(char)
            if line and width + advance > available:
                lines.append(line)
                line, width = "", 0
            line += char
            width += advance
        lines.append(line)
    text = "\n".join(lines)
    if not text.strip():
        return
    horizontal = title.get("h_alignment", "left")
    if horizontal not in {"left", "right", "center"}:
        horizontal = "left"
    draw = ImageDraw.Draw(image)
    box = draw.multiline_textbbox((0, 0), text, font=font)
    tw, th = box[2] - box[0], box[3] - box[1]
    x = {
        "left": pad,
        "center": (image.width - tw) / 2,
        "right": image.width - pad - tw,
    }[horizontal]
    vertical = title.get("v_alignment")
    y = (
        pad
        if vertical == "top"
        else image.height - pad - th
        if vertical == "bottom"
        else (image.height - th) / 2
    )
    draw.multiline_text(
        (x - box[0], y - box[1]),
        text,
        fill=_rgba(title.get("forecolor"), "#FF000000"),
        font=font,
        align=horizontal,
    )


def _ink(image, raw, gadget):
    canvas = gadget["canvas"]
    drawing, _ = _read_drawing(raw, canvas)
    sx, sy = image.width / canvas["width"], image.height / canvas["height"]
    for stroke in drawing["data"]["contents"]:
        kind = stroke.get("type")
        if kind not in {"pencil", "pen", "brush"}:
            continue
        data = stroke["data"]
        values = struct.iter_unpack(
            "<ff" if kind == "pencil" else "<fff",
            b64decode(data["$binary"], validate=True),
        )
        points = [
            (
                v[0] * sx,
                v[1] * sy,
                (data["width"] if kind == "pencil" else v[2]) * min(sx, sy) / 2,
            )
            for v in values
            if all(math.isfinite(a) for a in v)
        ]
        points = [
            (x, y, max(0.5, radius)) for x, y, radius in points if math.isfinite(radius)
        ]
        if not points:
            continue
        color = _rgba(data.get("color"), "#FF000000")
        layer = Image.new("RGBA", image.size)
        draw = ImageDraw.Draw(layer)
        points = _interpolate(points)
        for x, y, radius in points:
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)
        for (x, y, a), (u, v, b) in zip(points, points[1:]):
            length = math.hypot(u - x, v - y)
            if length:
                dx, dy = (y - v) / length, (u - x) / length
                draw.polygon(
                    [
                        (x + dx * a, y + dy * a),
                        (u + dx * b, v + dy * b),
                        (u - dx * b, v - dy * b),
                        (x - dx * a, y - dy * a),
                    ],
                    fill=color,
                )
        image.alpha_composite(layer)


def _interpolate(points):
    if len(points) < 3:
        return points
    result = []
    for i, (b, c) in enumerate(zip(points, points[1:])):
        a, d = points[max(i - 1, 0)], points[min(i + 2, len(points) - 1)]
        steps = max(1, min(32, math.ceil(math.hypot(c[0] - b[0], c[1] - b[1]) / 5)))
        for j in range(steps):
            t = j / steps
            x, y = (
                (
                    (-p + 3 * q - 3 * r + s) * t**3
                    + (2 * p - 5 * q + 4 * r - s) * t**2
                    + (-p + r) * t
                )
                / 2
                + q
                for p, q, r, s in zip(a[:2], b[:2], c[:2], d[:2])
            )
            result.append((x, y, b[2] + (c[2] - b[2]) * t))
    result.append(points[-1])
    return result


def _opaque(image):
    paper = Image.new("RGBA", image.size, "white")
    paper.alpha_composite(image)
    return paper.convert("RGB")
