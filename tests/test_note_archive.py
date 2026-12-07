import io
import json
import zipfile

import pytest

from loilonote import ProtocolError
from loilonote._formats.note import add_text_card, edit_card

HEADER = {"format": "note", "format_version": "3.15.0.0", "updater": {"id": 1}}


def make_archive(body, **extras):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, value in {"header": HEADER, "body": body, "version": 4}.items():
            archive.writestr(name, json.dumps(value))
        for name, content in extras.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_add_text_card_preserves_existing_note_and_assets():
    frame = {
        "id": "existing",
        "type": "picture",
        "content": {
            "asset": {"remote_id": "asset-a"},
            "rotated_image_archive": {"90": {"asset": {"remote_id": "asset-b"}}},
        },
        "gadgets": {"drawn": {"asset": {"remote_id": "asset-a"}}},
        "metadata": {
            "position": {"left": 32, "top": 0},
            "layout_size": {"width": 160, "height": 120},
        },
    }
    root = {"id": "existing", "children": []}
    body = {
        "format": "note",
        "version": "3.15.0.0",
        "features": ["sheet"],
        "data": {"frames": [frame], "tree_states": [root], "connections": []},
    }
    payload, version, assets = add_text_card(
        make_archive(body, extension=b"unchanged"),
        "課題🎉",
        author_id=2,
        author_name="Unit User",
        device_id="device",
    )
    assert version == 5 and assets == ["asset-a", "asset-b"]
    assert (
        payload.filename == "note.lnnote" and payload.content_type == "application/zip"
    )
    with zipfile.ZipFile(io.BytesIO(payload.content)) as archive:
        assert archive.read("extension") == b"unchanged"
        assert json.loads(archive.read("version")) == 5
        assert json.loads(archive.read("header"))["updater"] == {
            "id": 2,
            "device_id": "device",
        }
        updated = json.loads(archive.read("body"))
    added = updated["data"]["frames"].pop()
    assert updated["data"]["tree_states"].pop() == {"id": added["id"], "children": []}
    assert updated == body
    assert added["id"] != frame["id"] and added["type"] == "title"
    assert added["metadata"]["position"] == {"left": 216, "top": 0}
    title = added["gadgets"]["title"]
    assert title["text"] == "課題🎉"
    assert title["font_size"] == 30
    assert title["attribute_ranges"] == [
        {"index": i, "range": {"location": 0, "length": 4}} for i in range(3)
    ]


@pytest.mark.parametrize(
    "archive", [b"not a ZIP", make_archive({}, share_metadata=b"{}")]
)
def test_add_text_card_rejects_unsupported_archives(archive):
    with pytest.raises(ProtocolError):
        add_text_card(
            archive, "Text", author_id=2, author_name="Unit User", device_id="device"
        )


def test_add_text_card_with_custom_style_and_position():
    body = {
        "format": "note",
        "version": "3.15.0.0",
        "data": {"frames": [], "tree_states": []},
    }
    payload, _, _ = add_text_card(
        make_archive(body),
        "Styled",
        author_id=2,
        author_name="Unit User",
        device_id="device",
        position=(-12, 45.5),
        font_size=42,
        text_color="#ff1200ab",
    )
    with zipfile.ZipFile(io.BytesIO(payload.content)) as archive:
        (frame,) = json.loads(archive.read("body"))["data"]["frames"]
    assert frame["metadata"]["position"] == {"left": -12, "top": 45.5}
    title = frame["gadgets"]["title"]
    assert title["font_size"] == title["attributes"][0]["value"]["size"] == 42
    assert title["forecolor"] == title["attributes"][1]["value"] == "#FF1200AB"


def test_edit_card_preserves_other_data_and_assets():
    frame = {
        "id": "target",
        "type": "picture",
        "metadata": {
            "position": {"left": 0, "top": 8},
            "author": {"id": 1, "name": "Author"},
        },
        "content": {
            "backcolor": "#FFFFFFFF",
            "rotated_image_archive": {"90": {"remote_id": "rotation"}},
        },
        "gadgets": {"drawn": {"asset": {"remote_id": "ink"}}},
    }
    body = {
        "format": "note",
        "version": "3.15.0.0",
        "data": {
            "frames": [frame, {**frame, "id": "other"}],
            "tree_states": [{"id": "target"}, {"id": "other"}],
            "connections": [{"from": "target", "to": "other"}],
        },
    }
    source = make_archive(body)
    payload, version, assets = edit_card(
        source,
        "target",
        updater_id=2,
        device_id="device",
        background_color="#80ab3322",
        position=(80.5, 0),
    )
    assert version == 5 and assets == ["ink", "rotation"]
    with zipfile.ZipFile(io.BytesIO(payload.content)) as archive:
        actual = json.loads(archive.read("body"))
        assert json.loads(archive.read("header"))["updater"] == {
            "id": 2,
            "device_id": "device",
        }
    expected = json.loads(json.dumps(body))
    expected["data"]["frames"][0]["content"]["backcolor"] = "#80AB3322"
    expected["data"]["frames"][0]["metadata"]["position"] = {"left": 80.5, "top": 0}
    assert actual == expected
    with pytest.raises(ValueError, match="exactly one"):
        edit_card(source, "missing", updater_id=2, device_id="device", position=(0, 0))


@pytest.mark.parametrize(
    "options",
    [{"font_size": 0}, {"font_size": float("inf")}, {"text_color": "#112233"}],
)
def test_add_text_card_rejects_invalid_styles(options):
    with pytest.raises(ValueError):
        add_text_card(
            b"",
            "Text",
            author_id=2,
            author_name="Unit User",
            device_id="device",
            **options,
        )
