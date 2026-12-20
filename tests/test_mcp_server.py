"""MCP tool logic tests with a mocked transport."""

import io
import json
import zipfile

import httpx
import pytest

from loilonote import LoiLoNote, Session, mcp_server
from loilonote.exceptions import LoiLoError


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


@pytest.fixture(autouse=True)
def reset_client(monkeypatch):
    monkeypatch.setattr(mcp_server, "_client_instance", None)
    monkeypatch.setenv("LOILO_COOKIE", "connect.sid=x")


def install(monkeypatch, handler):
    def factory(*args, **kwargs):
        return LoiLoNote(
            Session("unit-token"),
            transport=httpx.MockTransport(handler),
        )

    monkeypatch.setattr(
        LoiLoNote, "from_cookies", classmethod(lambda cls, *a, **k: factory())
    )


def test_list_courses(monkeypatch):
    def handler(request):
        if request.url.path == "/api/courses/v3":
            return httpx.Response(
                200, json=[{"courses": [{"course_id": 42, "name": "Math"}]}]
            )
        return httpx.Response(200, json={"years": []})

    install(monkeypatch, handler)
    assert mcp_server.list_courses() == [
        {"course_id": 42, "name": "Math", "closed": None}
    ]


def test_list_cards(monkeypatch):
    def handler(request):
        assert request.url.path == "/api/notes/7"
        return httpx.Response(200, content=archive())

    install(monkeypatch, handler)
    assert mcp_server.list_cards("7") == []


def test_write_tools_rejected_without_allow_write(monkeypatch):
    monkeypatch.setattr(mcp_server, "_allow_write", False)
    with pytest.raises(LoiLoError, match="disabled"):
        mcp_server.add_text_card("1", "text")
    with pytest.raises(LoiLoError, match="disabled"):
        mcp_server.set_card_text("1", "0", "text")
    with pytest.raises(LoiLoError, match="disabled"):
        mcp_server.delete_card("1", "0")


def test_export_rejects_unknown_format():
    with pytest.raises(ValueError, match="format"):
        mcp_server.export_note("1", "/tmp/out.bin", format="docx")


def test_build_server_registers_read_tools_only_by_default():
    pytest.importorskip("mcp")
    server = mcp_server.build_server()
    names = {tool.name for tool in server._tool_manager.list_tools()}
    assert "list_courses" in names
    assert "add_text_card" not in names


def test_build_server_with_write_tools():
    pytest.importorskip("mcp")
    server = mcp_server.build_server(allow_write=True)
    names = {tool.name for tool in server._tool_manager.list_tools()}
    assert "add_text_card" in names
    assert "set_card_text" in names
    assert "delete_card" in names


def test_export_refuses_to_overwrite(tmp_path):
    target = tmp_path / "exists.pdf"
    target.write_bytes(b"important")
    with pytest.raises(ValueError, match="overwrite"):
        mcp_server.export_note("1", str(target), format="pdf")
    assert target.read_bytes() == b"important"


def test_export_zip_with_int_note_id(monkeypatch, tmp_path):
    def handler(request):
        assert request.url.path in ("/api/notes/7", "/api/notes/7/export")
        return httpx.Response(200, content=archive())

    install(monkeypatch, handler)
    target = tmp_path / "out.zip"
    assert mcp_server.export_note(7, str(target), format="zip") == str(target)
    assert target.exists()


def test_client_survives_consecutive_tool_calls(monkeypatch):
    """Regression: the client must not be closed after the first tool call."""

    def handler(request):
        if request.url.path == "/api/courses/v3":
            return httpx.Response(200, json=[{"courses": []}])
        return httpx.Response(200, json={"years": []})

    install(monkeypatch, handler)
    mcp_server.list_courses()
    assert mcp_server.list_courses() is not None


def test_inspect_note(monkeypatch):
    def handler(request):
        if request.url.path == "/api/notes/7":
            return httpx.Response(200, content=archive())
        return httpx.Response(200, json={"note": {"title": "t"}})

    install(monkeypatch, handler)
    result = mcp_server.inspect_note("7")
    assert result["card_count"] == 0
