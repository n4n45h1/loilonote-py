import io
import json
import struct
import wave
import zipfile
from urllib.parse import parse_qs

import httpx
import pytest
from PIL import Image

from loilonote import ProtocolError, Session
from loilonote._formats.cards import (
    add_asset_card,
    connect_cards,
    delete_card,
    disconnect_cards,
    download_card_asset,
    duplicate_card,
    export_note_archive,
    nest_card,
)
from loilonote._formats.media import add_card_recording, add_photo_card, add_quiz_card
from loilonote._internal.client import APIClient

UPDATER = {"updater_id": 2, "device_id": "test-device"}


def _archive(*, first_type="title", **extras):
    data = {
        "frames": [
            {
                "id": name,
                "type": first_type if name == "a" else "title",
                "metadata": {
                    "position": {"left": index * 100, "top": 0},
                    "layout_size": {"width": 160, "height": 120},
                },
                "content": {},
                "gadgets": {"bgm": {"asset": {"remote_id": "music"}}}
                if name == "a"
                else {},
            }
            for index, name in enumerate("abc")
        ],
        "tree_states": [{"id": name, "children": []} for name in "abc"],
        "connections": [],
        "pinned_items": [{"id": "a"}, {"id": "b"}],
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("version", "1")
        z.writestr("header", '{"format":"note","format_version":"3.15.0.0"}')
        z.writestr(
            "body", json.dumps({"format": "note", "version": "3.15.0.0", "data": data})
        )
        for name, contents in extras.items():
            z.writestr(name, contents)
    return out.getvalue()


def _data(upload):
    with zipfile.ZipFile(io.BytesIO(upload.content)) as z:
        assert z.read("extension") == b"preserved"
        return json.loads(z.read("body"))["data"]


def test_connect_disconnect_and_reject_cycle_or_clobber():
    original = _archive(extension=b"preserved")
    linked, version, assets = connect_cards(original, "a", "b", **UPDATER)
    assert (version, assets) == (2, ["music"])
    assert _data(linked)["connections"] == [
        {"from": "a", "to": "b", "as_different_group": False}
    ]
    with pytest.raises(ValueError, match="cycle"):
        connect_cards(linked.content, "b", "a", **UPDATER)
    with pytest.raises(ValueError, match="occupied"):
        connect_cards(linked.content, "a", "c", **UPDATER)
    with pytest.raises(ValueError, match="Disconnect"):
        nest_card(linked.content, "a", "c", **UPDATER)
    cut, _, _ = disconnect_cards(linked.content, "a", "b", **UPDATER)
    assert _data(cut)["connections"] == []


def test_nested_copy_and_delete_preserve_original_graph_and_assets():
    original = _archive(extension=b"preserved")
    nested, _, _ = nest_card(
        original, "b", "a", position=(40, 20), scale=0.5, **UPDATER
    )
    with pytest.raises(ValueError, match="subtree"):
        nest_card(nested.content, "a", "b", **UPDATER)
    copied, _, assets = duplicate_card(
        nested.content, "a", position=(220, 50), **UPDATER
    )
    assert assets == ["music"]
    d = _data(copied)
    assert d["tree_states"][:2] == _data(nested)["tree_states"]
    new_root = d["tree_states"][2]
    (child,) = new_root["children"]
    assert not {new_root["id"], child["id"]} & set("abc")
    frames = {f["id"]: f for f in d["frames"]}
    assert frames[child["id"]]["metadata"] == {
        "position": {"left": 260, "top": 70},
        "layout_size": {"width": 80, "height": 60},
    }
    deleted, _, assets = delete_card(copied.content, "a", **UPDATER)
    assert assets == ["music"]
    assert {f["id"] for f in _data(deleted)["frames"]} == {
        "c",
        new_root["id"],
        child["id"],
    }
    assert _data(deleted)["pinned_items"] == []


def test_add_asset_card_download_and_export():
    base = _archive(extension=b"preserved")
    payload, _, assets = add_asset_card(
        base,
        "file-id",
        kind="thinking_tool",
        extension=".pdf",
        author_id=2,
        author_name="Test",
        device_id="test-device",
        position=(0, 300),
        size=(1440, 1080),
    )
    added = _data(payload)["frames"][-1]
    assert added["type"] == "pdf" and added["content"]["usage"] == "thinking_tool"
    assert added["content"]["page_size"] == {"width": 1440, "height": 1080}
    assert assets == ["file-id", "music"]

    def handler(request):
        if request.url.path == "/api/assets/file-id":
            return httpx.Response(200, content=b"%PDF-")
        if request.url.path == "/api/notes/4":
            return httpx.Response(200, content=payload.content)
        assert request.url.path == "/api/notes/4/export" and request.method == "POST"
        assert json.loads(parse_qs(request.content.decode())["assets"][0]) == assets
        return httpx.Response(200, content=b"export")

    with APIClient(Session("unit"), transport=httpx.MockTransport(handler)) as client:
        assert download_card_asset(client, payload.content, added["id"]) == b"%PDF-"
        assert export_note_archive(client, 4) == b"export"


def test_card_tree_operations_reject_shared_archives():
    with pytest.raises(ProtocolError):
        delete_card(_archive(share_metadata=b"{}"), "a", **UPDATER)


@pytest.mark.parametrize("kind", ["quiz", "attendance"])
def test_duplicate_does_not_reuse_external_records(kind):
    with pytest.raises(ValueError, match="quiz or attendance"):
        duplicate_card(_archive(first_type=kind), "a", position=(0, 0), **UPDATER)


def test_photo_and_recording_uploads_use_assets_and_preserve_other_references():
    original = _archive(extension=b"preserved")
    image = io.BytesIO()
    Image.new("RGB", (800, 400)).save(image, format="JPEG")
    audio = io.BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\0\0" * 8000)
    uploaded = []
    assets = []

    def handler(request):
        if request.url.path == "/api/generic_files":
            uploaded.append((request.url.params["extension"], request.content))
            return httpx.Response(200, json={"id": f"file-{len(uploaded)}"})
        assert request.url.path == "/api/assets"
        assets.append(json.loads(request.content))
        return httpx.Response(200, json={"result": f"asset-{len(assets)}"})

    with APIClient(Session("test"), transport=httpx.MockTransport(handler)) as client:
        pic, version, refs = add_photo_card(
            client,
            original,
            image.getvalue(),
            author_id=2,
            author_name="Test",
            device_id="device",
            position=(100, 200),
        )
        assert (version, refs) == (2, ["asset-1", "music"])
        card = _data(pic)["frames"][-1]
        assert card["content"]["size"] == {"width": 800, "height": 400}
        assert card["content"]["asset"] == {"extension": ".jpg", "remote_id": "asset-1"}
        recorded, version, refs = add_card_recording(
            client, pic.content, card["id"], audio.getvalue(), **UPDATER
        )
        assert (version, refs) == (3, ["asset-1", "asset-2", "music"])
        card = _data(recorded)["frames"][-1]
        assert card["metadata"]["duration"] == 1
        assert card["gadgets"]["naration"] == {
            "start_point": 0,
            "start_point_adjustment": 0,
            "source_volume": 1,
            "asset": {"extension": ".wav", "remote_id": "asset-2"},
        }
        with pytest.raises(ValueError, match="already has a recording"):
            add_card_recording(
                client, recorded.content, card["id"], audio.getvalue(), **UPDATER
            )

    assert uploaded[0] == (".jpg", image.getvalue())
    assert uploaded[3] == (".wav", audio.getvalue())
    for item, size in zip(uploaded[1:3], ((640, 320), (160, 80)), strict=True):
        assert item[0] == ".png"
        with Image.open(io.BytesIO(item[1])) as preview:
            assert preview.size == size
    assert json.loads(assets[0]["thumbnails"]) == [
        {"index": 0, "medium": "file-2", "small": "file-3"}
    ]
    assert json.loads(assets[1]["metadata"]) == [{"duration": 1}]


def test_photo_applies_exif_orientation_without_changing_original():
    original = io.BytesIO()
    image = Image.new("RGB", (80, 40), "red")
    image.paste("blue", (0, 0, 40, 40))
    exif = image.getexif()
    exif[274] = 6
    image.save(original, format="JPEG", exif=exif)
    uploaded = []

    def handler(request):
        if request.url.path == "/api/generic_files":
            uploaded.append(request.content)
            return httpx.Response(200, json={"id": f"file-{len(uploaded)}"})
        assert request.url.path == "/api/assets"
        return httpx.Response(200, json={"result": "asset"})

    with APIClient(Session("test"), transport=httpx.MockTransport(handler)) as client:
        payload, _, _ = add_photo_card(
            client,
            _archive(extension=b"preserved"),
            original.getvalue(),
            author_id=2,
            author_name="Test",
            device_id="device",
            position=(0, 0),
        )
    card = _data(payload)["frames"][-1]
    assert card["content"]["size"] == {"width": 40, "height": 80}
    assert card["metadata"]["layout_size"] == {"width": 60, "height": 120}
    assert uploaded[0] == original.getvalue()
    for thumbnail in uploaded[1:]:
        with Image.open(io.BytesIO(thumbnail)) as preview:
            assert preview.size == (40, 80)
            assert preview.getpixel((20, 20))[2] > 240
            assert preview.getpixel((20, 60))[0] > 240


def test_photo_ignores_invalid_exif_when_pixels_are_readable():
    original = io.BytesIO()
    Image.new("RGB", (80, 40), "blue").save(
        original, format="PNG", exif=b"Exif\0\0BROKEN!!"
    )
    uploaded = []

    def handler(request):
        if request.url.path == "/api/generic_files":
            uploaded.append(request.content)
            return httpx.Response(200, json={"id": f"file-{len(uploaded)}"})
        assert request.url.path == "/api/assets"
        return httpx.Response(200, json={"result": "asset"})

    with APIClient(Session("test"), transport=httpx.MockTransport(handler)) as client:
        payload, _, _ = add_photo_card(
            client,
            _archive(extension=b"preserved"),
            original.getvalue(),
            author_id=2,
            author_name="Test",
            device_id="device",
            position=(0, 0),
        )
    assert _data(payload)["frames"][-1]["content"]["size"] == {
        "width": 80,
        "height": 40,
    }
    assert uploaded[0] == original.getvalue()
    assert len(uploaded) == 3
    for thumbnail in uploaded[1:]:
        with Image.open(io.BytesIO(thumbnail)) as preview:
            assert preview.size == (80, 40)
            assert preview.getpixel((0, 0)) == (0, 0, 255, 255)
            assert "exif" not in preview.info


def test_recording_supports_extensible_24_bit_pcm_without_reencoding():
    pcm = bytes.fromhex("0100000000001000800000aa00389b71")
    fmt = struct.pack("<HHIIHHHHI", 0xFFFE, 2, 8000, 48000, 6, 24, 22, 24, 3)
    samples = bytes(24000)
    chunks = (
        b"JUNK\x01\x00\x00\x00x\x00"
        + b"fmt "
        + struct.pack("<I", len(fmt) + len(pcm))
        + fmt
        + pcm
        + b"data"
        + struct.pack("<I", len(samples))
        + samples
    )
    wav = b"RIFF" + struct.pack("<I", len(chunks) + 4) + b"WAVE" + chunks
    requests = []

    def handler(request):
        requests.append(request)
        if request.url.path == "/api/generic_files":
            assert request.content == wav
            return httpx.Response(200, json={"id": "file"})
        assert request.url.path == "/api/assets"
        assert json.loads(json.loads(request.content)["metadata"]) == [
            {"duration": 0.5}
        ]
        return httpx.Response(200, json={"result": "recording"})

    with APIClient(Session("test"), transport=httpx.MockTransport(handler)) as client:
        original = _archive(extension=b"preserved")
        payload, _, assets = add_card_recording(client, original, "a", wav, **UPDATER)
        assert assets == ["music", "recording"]
        assert _data(payload)["frames"][0]["gadgets"]["naration"]["asset"] == {
            "remote_id": "recording",
            "extension": ".wav",
        }
        with pytest.raises(ValueError, match="PCM WAV"):
            add_card_recording(
                client, original, "a", wav.replace(pcm, b"\x03" + pcm[1:]), **UPDATER
            )
        with pytest.raises(ValueError, match="Truncated WAV"):
            add_card_recording(client, original, "a", wav[:-1], **UPDATER)
    assert len(requests) == 2


@pytest.mark.parametrize("preset", ["test", "survey"])
def test_quiz_card_references_owned_cover_without_creating_new_quiz(preset):
    class QuizService:
        def get_quiz_cover(self, quiz_id):
            assert quiz_id == "existing-quiz"
            return {"author": {"id": "2"}, "title": "Example", "questionCount": 3}

    arguments = {
        "author_id": 2,
        "author_name": "Test",
        "device_id": "device",
        "position": (0, 0),
        "preset": preset,
    }
    original = _archive(extension=b"preserved")
    payload, version, assets = add_quiz_card(
        QuizService(), original, "existing-quiz", **arguments
    )
    assert (version, assets) == (2, ["music"])
    card = _data(payload)["frames"][-1]
    assert card["type"] == "quiz"
    assert card["content"]["quiz_id"] == "existing-quiz"
    assert card["content"]["preset"] == preset
    assert card["content"]["title"] == "Example"
    assert card["content"]["question_count"] == 3
    assert _data(payload)["tree_states"][-1]["id"] == card["id"]
    with pytest.raises(ValueError, match="belong"):
        add_quiz_card(
            QuizService(), original, "existing-quiz", **(arguments | {"author_id": 3})
        )
