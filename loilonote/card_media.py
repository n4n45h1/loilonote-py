"""Create private-note cards from media or attach audio to an existing card."""

import io
import math
import struct
from typing import Literal

from PIL import Image, ImageOps, UnidentifiedImageError

from .card_operations import _Cards, _Revision, add_asset_card
from .client import LoiLoNote
from .errors import ProtocolError
from .handwriting import _png, _upload_file
from .note_archive import (
    _asset_ids,
    _find_card,
    _pack_note,
    _position,
    _read_note,
    _validate_updater,
)

_PCM_SUBFORMAT = bytes.fromhex("0100000000001000800000aa00389b71")


def add_photo_card(
    client: LoiLoNote,
    archive: bytes,
    image: bytes,
    *,
    author_id: int,
    author_name: str,
    device_id: str,
    position: tuple[float, float],
) -> _Revision:
    """Upload a JPEG or PNG and return the revision for a new picture card."""
    _Cards(archive, author_id, device_id)
    _position(position)
    if not author_name:
        raise ValueError("Card author name is required")
    try:
        with Image.open(io.BytesIO(image), formats=("JPEG", "PNG")) as source:
            extension, mime = (
                (".jpg", "image/jpeg")
                if source.format == "JPEG"
                else (".png", "image/png")
            )
            source.load()
            try:
                oriented = ImageOps.exif_transpose(source)
            except (OSError, SyntaxError, ValueError, struct.error):
                oriented = source
            preview = oriented.convert("RGBA")
            if oriented is source:
                preview.info.pop("exif", None)
            size = preview.size
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("Expected a readable PNG or JPEG") from None

    thumbnails = {"index": 0}
    file_id = _upload_file(client, extension, mime, image)
    for level, bounds in (("medium", (640, 480)), ("small", (160, 120))):
        preview.thumbnail(bounds)
        thumbnails[level] = _upload_file(client, ".png", "image/png", _png(preview))
    asset_id = _create_media_asset(client, file_id, {}, [thumbnails])
    return add_asset_card(
        archive,
        asset_id,
        kind="picture",
        extension=extension,
        author_id=author_id,
        author_name=author_name,
        device_id=device_id,
        position=position,
        size=size,
    )


def add_card_recording(
    client: LoiLoNote,
    archive: bytes,
    card_id: str,
    audio: bytes,
    *,
    updater_id: int,
    device_id: str,
    format: Literal["wav", "webm"] = "wav",
    duration: float | None = None,
    replace: bool = False,
) -> _Revision:
    """Upload narration for an existing non-media card and return a revision."""
    _validate_updater(updater_id, device_id)
    entries, body, header, version, _ = _read_note(archive)
    card = _find_card(body, card_id)
    if card["type"] not in {"title", "picture", "pdf"}:
        raise ValueError("Recording is supported on text, picture and PDF cards")
    if card["gadgets"].get("naration") and not replace:
        raise ValueError("Card already has a recording; specify replace=True")

    if format == "wav":
        duration = _pcm_wav_duration(audio)
        extension, mime = ".wav", "audio/wav"
    elif format == "webm":
        if not audio.startswith(b"\x1a\x45\xdf\xa3"):
            raise ValueError("Expected WebM container data")
        extension, mime = ".webm", "audio/webm"
    else:
        raise ValueError("Unsupported recording format")
    if duration is None or not math.isfinite(duration) or duration <= 0:
        raise ValueError("Recording duration must be finite and positive")
    file_id = _upload_file(client, extension, mime, audio)
    asset_id = _create_media_asset(client, file_id, {"duration": duration}, [])
    existing = card["gadgets"].get("naration") or {}
    card["gadgets"]["naration"] = {
        "start_point": 0,
        "start_point_adjustment": 0,
        "source_volume": existing.get("source_volume", 1),
        "asset": {"remote_id": asset_id, "extension": extension},
    }
    if card["metadata"].get("unlimited_recording_time"):
        card["metadata"]["duration"] = duration
    return _pack_note(
        entries,
        body,
        header,
        version,
        sorted(set(_asset_ids(body["data"]))),
        updater_id,
        device_id,
    )


def add_quiz_card(
    client: LoiLoNote,
    archive: bytes,
    quiz_id: str,
    *,
    preset: Literal["test", "survey"],
    author_id: int,
    author_name: str,
    device_id: str,
    position: tuple[float, float],
) -> _Revision:
    """Return a revision referencing a quiz the caller already owns."""
    note = _Cards(archive, author_id, device_id)
    center = _position(position)
    if not quiz_id or not author_name or preset not in {"test", "survey"}:
        raise ValueError("Quiz ID, preset and author name are required")
    cover = client.get_quiz_cover(quiz_id)
    try:
        author, title, count = cover["author"], cover["title"], cover["questionCount"]
        if not isinstance(title, str) or type(count) is not int or count < 0:
            raise ValueError
        owner_id = author["id"]
    except (KeyError, TypeError, ValueError):
        raise ProtocolError("Invalid quiz cover response") from None
    if str(owner_id) != str(author_id):
        raise ValueError("Quiz cover must belong to the card author")

    card_id = note.new_id()
    note.data["frames"].append(
        {
            "id": card_id,
            "type": "quiz",
            "metadata": {
                "position": center,
                "layout_size": {"width": 160, "height": 120},
                "author": {"id": author_id, "name": author_name},
                "duration": 5,
                "unlimited_recording_time": True,
            },
            "content": {
                "size": {"width": 1024, "height": 768},
                "backcolor": "#FFFFFFFF",
                "margins": dict.fromkeys(("left", "right", "top", "bottom"), 0),
                "quiz_id": quiz_id,
                "quiz_author": author,
                "preset": preset,
                "title": title,
                "question_count": count,
                "isAnswered": False,
                "is_result_opened": True,
            },
            "gadgets": {},
        }
    )
    note.data["tree_states"].append({"id": card_id, "children": []})
    return note.pack()


def _pcm_wav_duration(audio: bytes) -> float:
    if len(audio) < 12 or audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
        raise ValueError("Expected PCM WAV data")
    end = 8 + struct.unpack_from("<I", audio, 4)[0]
    if end > len(audio):
        raise ValueError("Truncated WAV data")
    offset = 12
    frame_size = rate = 0
    while offset + 8 <= end:
        chunk = audio[offset : offset + 4]
        size = struct.unpack_from("<I", audio, offset + 4)[0]
        start = offset + 8
        if start + size > end:
            raise ValueError("Truncated WAV data")
        if chunk == b"fmt " and size >= 16:
            tag, channels, rate, _, frame_size, bits = struct.unpack_from(
                "<HHIIHH", audio, start
            )
            if tag == 0xFFFE and size >= 40:
                extra_size, valid_bits = struct.unpack_from("<HH", audio, start + 16)
                if (
                    22 <= extra_size <= size - 18
                    and 0 < valid_bits <= bits
                    and audio[start + 24 : start + 40] == _PCM_SUBFORMAT
                ):
                    tag = 1
            if (
                tag != 1
                or not (channels and rate and bits)
                or frame_size != channels * ((bits + 7) // 8)
            ):
                raise ValueError("Expected PCM WAV data")
        elif chunk == b"data" and frame_size:
            if size % frame_size:
                raise ValueError("Truncated WAV data")
            return (size // frame_size) / rate
        offset = start + size + size % 2
    raise ValueError("Expected PCM WAV data")


def _create_media_asset(client, file_id, metadata, thumbnails):
    asset_id = client.create_asset(
        generic_file_id=file_id,
        page_count=1,
        metadata=[metadata],
        thumbnails=thumbnails,
    )
    if not isinstance(asset_id, str) or not asset_id:
        raise ProtocolError("Media asset response is missing a remote ID")
    return asset_id
