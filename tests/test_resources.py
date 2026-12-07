import io
import json
import zipfile
from unittest.mock import Mock

import httpx
import pytest

from loilonote import (
    EditorIdentity,
    LoiLoNote,
    NoteConflictError,
    NoteDocument,
    NoteHeaders,
    Notes,
    ProtocolError,
    Session,
)


def archive():
    result = io.BytesIO()
    body = {
        "format": "note",
        "version": "3.15.0.0",
        "data": {"frames": [], "tree_states": [], "connections": []},
    }
    header = {"format": "note", "format_version": "3.15.0.0"}
    with zipfile.ZipFile(result, "w") as out:
        for name, value in (("body", body), ("header", header), ("version", 4)):
            out.writestr(name, json.dumps(value))
    return result.getvalue()


def test_scoped_courses_and_lazy_notes():
    def handler(request):
        if request.url.path == "/api/courses/v3":
            return httpx.Response(
                200, json=[{"courses": [{"course_id": 42, "name": "Math"}]}]
            )
        assert request.url.path == "/api/notes/v2"
        assert request.url.params["course_id"] == "42"
        assert request.url.params["limit"] == "1"
        if "next_page_key" not in request.url.params:
            return httpx.Response(
                200, json={"notes": [{"id": 1, "name": "A"}], "next_page_key": "x"}
            )
        assert request.url.params["next_page_key"] == "x"
        return httpx.Response(200, json={"notes": [{"id": 2, "name": "B"}]})

    with LoiLoNote(Session("unit-token"), transport=httpx.MockTransport(handler)) as c:
        course = c.courses.list()[0]
        assert course.name == "Math"
        assert [(n.id, n.name) for n in course.notes.iter(page_size=1)] == [
            (1, "A"),
            (2, "B"),
        ]
        assert [n.id for n in course.notes.list(page_size=1, max_items=1)] == [1]
        assert course.notes.list(max_items=0) == []


def test_repeated_pagination_cursor_rejected():
    def handler(request):
        return httpx.Response(200, json={"notes": [], "next_page_key": "repeated"})

    with LoiLoNote(Session("unit-token"), transport=httpx.MockTransport(handler)) as c:
        with pytest.raises(ProtocolError, match="repeated"):
            c.notes.list()


def test_assignments_pagination():
    def handler(request):
        assert request.url.path == "/api/courses/42/submissions/v2"
        if "next_page_key" in request.url.params:
            return httpx.Response(200, json={"submissions": [{"id": 2}]})
        return httpx.Response(
            200, json={"submissions": [{"id": 1}], "next_page_key": "x"}
        )

    with LoiLoNote(Session("unit-token"), transport=httpx.MockTransport(handler)) as c:
        assert c.assignments.list(42) == [{"id": 1}, {"id": 2}]


def editable():
    client = Mock()
    client.get_note_headers.return_value = NoteHeaders(4, 99, "other-device")
    client.upload_note.return_value = {"ok": True}
    note = NoteDocument(
        client,
        42,
        archive(),
        course_id="self-study",
        editor=EditorIdentity(2, "Own User", "own-device"),
    )
    return client, note


def test_edits_are_local_and_save_as_one_revision():
    client, note = editable()
    first = note.add_text("One")
    note.add_text("Two")
    note.edit_card(first.id, background_color="#FFB3DDFC")
    assert note.text == "One\n\nTwo"
    assert note.version == 4 and note.dirty
    assert client.mock_calls == []
    assert note.save() == {"ok": True}
    client.get_note_headers.assert_called_once_with(42)
    kwargs = client.upload_note.call_args.kwargs
    assert kwargs["version"] == 5
    assert kwargs["course_id"] == "self-study"
    with zipfile.ZipFile(io.BytesIO(kwargs["data"].content)) as data:
        assert json.loads(data.read("version")) == 5
        assert json.loads(data.read("header"))["updater"]["id"] == 2
        frames = json.loads(data.read("body"))["data"]["frames"]
        assert len(frames) == 2
        assert frames[0]["content"]["backcolor"] == "#FFB3DDFC"
    assert note.version == 5 and not note.dirty
    assert note.save() is None
    client.upload_note.assert_called_once()


def test_changed_or_missing_revision_prevents_write():
    client, note = editable()
    note.add_text("Local")
    client.get_note_headers.return_value = NoteHeaders(5, 2, "device")
    with pytest.raises(NoteConflictError):
        note.save()
    client.get_note_headers.return_value = NoteHeaders(None, 2, "device")
    with pytest.raises(ProtocolError, match="revision"):
        note.save()
    assert note.dirty
    client.upload_note.assert_not_called()


def test_discard_and_explicit_editor():
    client, note = editable()
    note.add_text("Local")
    note.discard()
    assert not note.dirty and not note.cards
    assert note.save() is None
    assert client.mock_calls == []
    readonly = NoteDocument(client, 42, archive())
    with pytest.raises(ValueError, match="EditorIdentity"):
        readonly.add_text("Not allowed")


def test_failed_upload_keeps_pending_changes():
    client, note = editable()
    note.add_text("Local")
    client.upload_note.side_effect = RuntimeError("upload failed")
    with pytest.raises(RuntimeError, match="upload failed"):
        note.save()
    assert note.dirty and note.version == 4


def test_read_document_from_real_client_and_render_offline():
    def handler(request):
        assert request.url.path == "/api/notes/42"
        return httpx.Response(200, content=archive())

    with LoiLoNote(Session("unit-token"), transport=httpx.MockTransport(handler)) as c:
        note = c.notes.get(42, course_id="self-study")
        assert note.cards == ()
        assert note.render().size == (1, 1)


def test_card_collection_and_duplicate():
    client, note = editable()
    cards = note.cards
    first = cards.add_text("First")
    assert len(cards) == 1
    assert cards.get(first.id) == first
    cards.edit(first.id, background_color="#FFB3DDFC")
    copy = cards.duplicate(first.id, position=(400, 100))
    assert copy.id != first.id
    assert copy.text == first.text
    assert len(cards) == 2
    cards.delete(first.id)
    assert cards.list() == [copy]
    assert client.mock_calls == []


def test_note_ref_supplies_metadata_without_extra_request():
    def handler(request):
        if request.url.path == "/api/notes/v2":
            return httpx.Response(200, json={"notes": [{"id": 42, "name": "Memo"}]})
        assert request.url.path == "/api/notes/42"
        return httpx.Response(200, content=archive())

    with LoiLoNote(Session("unit-token"), transport=httpx.MockTransport(handler)) as c:
        note = c.notes.list()[0].open()
        assert note.name == "Memo"
        assert note.raw["id"] == 42


def test_note_metadata_is_lazy():
    client = Mock()
    client.get_note_info.return_value = {"id": 42, "name": "Memo"}
    note = NoteDocument(client, 42, archive())
    assert client.mock_calls == []
    assert note.name == "Memo"
    assert note.raw["id"] == 42
    client.get_note_info.assert_called_once_with(42)


def test_scoped_search_does_not_silently_search_all_notes():
    client = Mock()
    with pytest.raises(ValueError, match="global"):
        Notes(client, course_id=42).search("test")
    client.search_notes.assert_not_called()


def test_resource_records_and_scoped_assignments():
    def handler(request):
        if request.url.path == "/api/courses/v3":
            return httpx.Response(
                200, json=[{"courses": [{"course_id": 42, "name": "Math"}]}]
            )
        if request.url.path == "/api/courses/42/submissions/v2":
            return httpx.Response(
                200, json={"submissions": [{"id": 7, "submission_number": 2}]}
            )
        assert request.url.path == "/api/document_groups/3/contents"
        return httpx.Response(
            200, json={"id": 3, "documents": [{"id": 9, "name": "Worksheet"}]}
        )

    with LoiLoNote(Session("unit-token"), transport=httpx.MockTransport(handler)) as c:
        assignment = c.courses.list()[0].assignments.list()[0]
        assert assignment.id == 7 and assignment.submission_number == 2
        assert assignment["id"] == 7
        folder = c.materials.get(3)
        assert folder.id == 3 and folder.documents[0].name == "Worksheet"
        assert folder["documents"] == [{"id": 9, "name": "Worksheet"}]
