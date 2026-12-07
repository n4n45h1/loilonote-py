import io
import json
import struct
import zipfile
from base64 import b64decode

import httpx
import pytest
from PIL import Image

from loilonote import ProtocolError, Session
from loilonote._formats.strokes import add_stroke
from loilonote._internal.client import APIClient


def make_note(**extra_members):
    card = {
        "id": "card",
        "type": "title",
        "content": {"size": {"width": 1024, "height": 768}},
        "gadgets": {"annotations": {"asset": {"remote_id": "annotation"}}},
    }
    body = {
        "format": "note",
        "version": "3.15.0.0",
        "data": {"frames": [card], "tree_states": [{"id": "card", "children": []}]},
    }
    header = {"format": "note", "format_version": "3.15.0.0"}
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        for name, value in {"header": header, "body": body, "version": 1}.items():
            archive.writestr(name, json.dumps(value))
        for name, content in extra_members.items():
            archive.writestr(name, content)
    return output.getvalue()


def read_member(raw, name):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        return json.loads(archive.read(name))


def test_add_stroke_creates_and_replaces_asset_without_dropping_ink():
    uploads = []
    created = []

    def handler(request):
        path = request.url.path
        if path == "/api/generic_files":
            index = len(uploads)
            extension = ".lnstroke" if index % 3 == 0 else ".png"
            assert request.url.params["extension"] == extension
            assert request.headers["content-type"] == (
                "application/zip" if extension == ".lnstroke" else "image/png"
            )
            uploads.append(request.content)
            return httpx.Response(200, json={"id": f"file-{index}"})
        if path == "/api/assets":
            start = len(created) * 3
            body = json.loads(request.content)
            assert body["generic_file_id"] == f"file-{start}"
            assert body["page_count"] == 1
            assert json.loads(body["thumbnails"]) == [
                {
                    "index": 0,
                    "small": f"file-{start + 1}",
                    "medium": f"file-{start + 2}",
                }
            ]
            asset_id = f"asset-{start}"
            created.append(asset_id)
            return httpx.Response(200, json={"result": asset_id})
        if path == "/api/assets/asset-0":
            return httpx.Response(200, content=uploads[0])
        assert path == "/api/assets/asset-0/thumbnail/0/medium"
        return httpx.Response(200, content=uploads[2])

    source = make_note()
    updater = {"updater_id": 2, "device_id": "device"}
    with APIClient(Session("test"), transport=httpx.MockTransport(handler)) as client:
        first, version, assets = add_stroke(
            client, source, "card", [(100, 100), (500, 100)], "#FF0000FF", 12, **updater
        )
        assert (version, assets) == (2, ["annotation", "asset-0"])
        second, version, assets = add_stroke(
            client,
            first.content,
            "card",
            [(100, 300), (500, 300, 20)],
            "#FFFF0000",
            10,
            tool="pen",
            **updater,
        )
        assert (version, assets) == (3, ["annotation", "asset-3"])

    first_ink = read_member(uploads[0], "data")["data"]
    final_ink = read_member(uploads[3], "data")["data"]
    assert final_ink["canvas"] == first_ink["canvas"] == {"width": 1024, "height": 768}
    old, new = final_ink["contents"]
    assert [old] == first_ink["contents"] and old["id"] != new["id"]
    assert old["type"] == "pencil" and old["data"]["width"] == 12
    assert struct.unpack("<ffff", b64decode(old["data"]["$binary"])) == (
        100,
        100,
        500,
        100,
    )
    assert new["type"] == "pen" and "width" not in new["data"]
    assert list(struct.iter_unpack("<fff", b64decode(new["data"]["$binary"]))) == [
        (100, 300, 10),
        (500, 300, 20),
    ]
    with Image.open(io.BytesIO(uploads[5])) as thumbnail:
        assert thumbnail.size == (640, 480)
        assert thumbnail.getpixel((150, 62)) == (0, 0, 255, 255)
        assert thumbnail.getpixel((150, 188)) == (255, 0, 0, 255)

    body = read_member(second.content, "body")
    (card,) = body["data"]["frames"]
    assert card["gadgets"].pop("drawn")["asset"] == {"remote_id": "asset-3"}
    assert body == read_member(source, "body")
    assert read_member(second.content, "header")["updater"] == {
        "id": 2,
        "device_id": "device",
    }


@pytest.mark.parametrize(
    ("archive", "card", "points", "expected"),
    [
        (make_note(share_metadata=b"{}"), "card", [(0, 0)], ProtocolError),
        (make_note(), "missing", [(0, 0)], ValueError),
        (make_note(), "card", [], ValueError),
        (make_note(), "card", [(float("inf"), 0)], ValueError),
    ],
)
def test_add_stroke_rejects_invalid_inputs_before_requests(
    archive, card, points, expected
):
    def handler(request):
        pytest.fail("Invalid input must not make a request")

    with APIClient(Session("test"), transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(expected):
            add_stroke(
                client,
                archive,
                card,
                points,
                "#FF000000",
                5,
                updater_id=1,
                device_id="device",
            )
