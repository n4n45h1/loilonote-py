import io
import json
import zipfile

import pytest

from loilonote import ProtocolError, add_text_card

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
