import io
import json
import re
import struct
import zipfile
from base64 import b64encode

from PIL import Image

from loilonote.rendering import _renderer, render_card, render_note, render_note_pdf


def _zip(**entries):
    result = io.BytesIO()
    with zipfile.ZipFile(result, "w") as archive:
        for key, value in entries.items():
            archive.writestr(key, json.dumps(value))
    return result.getvalue()


def _frame(card_id, color, *, center=(0, 0), size=(100, 100), kind="title"):
    return {
        "id": card_id,
        "type": kind,
        "metadata": {
            "position": dict(zip(("left", "top"), center)),
            "layout_size": dict(zip(("width", "height"), size)),
        },
        "content": {"backcolor": color, "size": {"width": 100, "height": 100}},
        "gadgets": {},
    }


def _tree(card_id, *children):
    return {"id": card_id, "children": list(children)}


def _note(frames, tree, *edges):
    return _zip(
        body={
            "format": "note",
            "version": "3.15.0.0",
            "data": {"frames": frames, "tree_states": tree, "connections": list(edges)},
        },
        header={"format": "note", "format_version": "3.15.0.0"},
        version=1,
    )


def test_render_text_and_layered_ink():
    frame = _frame("a", "#80FFFF00")
    canvas = {"width": 100, "height": 100}
    frame["gadgets"] = {
        "title": {
            "text": "Loilo",
            "font_size": 60,
            "forecolor": "#FF008000",
            "h_alignment": "center",
            "v_alignment": "middle",
        },
        "drawn": {"canvas": canvas, "asset": {"remote_id": "ink"}},
    }
    strokes = []
    for kind, fmt, points, color in [
        ("pencil", "<ffff", (10, 10, 90, 10), "#FFFF0000"),
        ("pen", "<ffffff", (10, 80, 4, 90, 80, 20), "#FF0000FF"),
        ("brush", "<fff", (20, 65, 8), "#FF102030"),
    ]:
        strokes.append(
            {
                "id": kind,
                "type": kind,
                "data": {
                    "color": color,
                    "width": 6,
                    "$binary": b64encode(struct.pack(fmt, *points)).decode(),
                },
            }
        )
    ink = _zip(
        data={
            "format": "drawn",
            "version": "1.3.0.0",
            "data": {"canvas": canvas, "contents": strokes},
        }
    )
    result = render_card(
        _note([frame], [_tree("a")]), "a", assets={"ink": ink}, max_size=100
    )
    assert result.getpixel((0, 0)) == (255, 255, 0, 128)
    assert result.getpixel((60, 10)) == (255, 0, 0, 255)
    assert result.getpixel((90, 86)) == (0, 0, 255, 255)
    assert result.getpixel((10, 86)) == (255, 255, 0, 128)
    assert result.getpixel((20, 65)) == (16, 32, 48, 255)
    assert any((0, 128, 0, 255) == color for _, color in result.getcolors(10000))


def test_render_desk_connections_nested_card_and_multi_page_pdf():
    parent = _frame("a", "#FFFF0000")
    child = _frame("b", "#FF0000FF", center=(15, 10), size=(20, 20))
    second = _frame("c", "#FFFFFFFF", center=(150, 0))
    note = _note(
        [parent, child, second],
        [_tree("a", _tree("b")), _tree("c")],
        {"from": "a", "to": "c"},
    )
    card = render_card(note, "a", max_size=100)
    assert card.getpixel((65, 60)) == (0, 0, 255, 255)
    assert card.getpixel((10, 10)) == (255, 0, 0, 255)
    desk = render_note(note, max_size=250)
    assert desk.getpixel((125, desk.height // 2)) == (142, 166, 189, 255)
    assert desk.getpixel((125, 1)) == (38, 56, 78, 255)
    pdf = render_note_pdf(note, max_size=60)
    assert pdf.startswith(b"%PDF-")
    assert len(re.findall(rb"/Type /Page\b", pdf)) == 2


def test_render_photo_uses_exif_and_pdf_card_uses_thumbnail():
    photo = _frame("p", "#FF000000", kind="picture")
    pdf = _frame("d", "#FFFFFFFF", kind="pdf")
    photo["content"]["asset"] = {"remote_id": "photo"}
    pdf["content"]["asset"] = {"remote_id": "document"}
    pdf["content"]["page_index"] = 2
    jpeg = io.BytesIO()
    pixels = Image.new("RGB", (80, 40), "#0000FF")
    pixels.paste("#FF0000", (40, 0, 80, 40))
    exif = pixels.getexif()
    exif[274] = 6
    pixels.save(jpeg, format="JPEG", exif=exif)
    png = io.BytesIO()
    Image.new("RGB", (30, 30), "lime").save(png, "PNG")

    class Assets:
        def get_asset_thumbnail(self, asset_id, index, size):
            assert (asset_id, index, size) == ("document", 2, "medium")
            return png.getvalue()

    note = _note([photo, pdf], [_tree("p"), _tree("d")])
    actual = render_card(note, "p", assets={"photo": jpeg.getvalue()}, max_size=100)
    assert actual.getpixel((5, 5)) == (0, 0, 0, 255)
    assert actual.getpixel((50, 15))[2] > 240
    assert actual.getpixel((50, 85))[0] > 240
    assert _renderer.render_card(note, "d", Assets(), max_size=100).getpixel(
        (55, 55)
    ) == (
        0,
        255,
        0,
        255,
    )
