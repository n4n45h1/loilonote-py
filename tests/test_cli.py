"""CLI behavior tests with a mocked transport."""

import io
import json
import zipfile

import httpx
import pytest

from loilonote import LoiLoNote, Session
from loilonote.cli import main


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


def client_factory(monkeypatch, handler):
    def factory(args):
        return LoiLoNote(
            Session("unit-token"),
            transport=httpx.MockTransport(handler),
        )

    monkeypatch.setattr("loilonote.cli._client", factory)
    monkeypatch.setenv("LOILO_COOKIE", "connect.sid=x")


def test_courses_json(monkeypatch, capsys):
    def handler(request):
        if request.url.path == "/api/courses/v3":
            return httpx.Response(
                200, json=[{"courses": [{"course_id": 42, "name": "Math"}]}]
            )
        return httpx.Response(200, json={"years": []})

    client_factory(monkeypatch, handler)
    assert main(["--json", "courses"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out == [{"course_id": 42, "name": "Math", "closed": None}]


def test_courses_human(monkeypatch, capsys):
    def handler(request):
        if request.url.path == "/api/courses/v3":
            return httpx.Response(
                200, json=[{"courses": [{"course_id": 42, "name": "Math"}]}]
            )
        return httpx.Response(200, json={"years": []})

    client_factory(monkeypatch, handler)
    assert main(["courses"]) == 0
    assert "42\tMath" in capsys.readouterr().out


def test_missing_cookie_exits(monkeypatch):
    monkeypatch.delenv("LOILO_COOKIE", raising=False)
    with pytest.raises(SystemExit, match="LOILO_COOKIE"):
        main(["courses"])


def test_write_requires_allow_write(monkeypatch):
    monkeypatch.setenv("LOILO_COOKIE", "connect.sid=x")
    with pytest.raises(SystemExit, match="--allow-write"):
        main(["note", "set-text", "1", "0", "text"])


def test_note_show(monkeypatch, capsys):
    def handler(request):
        assert request.url.path == "/api/notes/7"
        return httpx.Response(200, content=archive())

    client_factory(monkeypatch, handler)
    assert main(["note", "show", "7"]) == 0
    assert capsys.readouterr().out == ""


def test_assignments_filters_unsubmitted(monkeypatch, capsys):
    def handler(request):
        if request.url.path == "/api/courses/v3":
            return httpx.Response(
                200, json=[{"courses": [{"course_id": 42, "name": "Math"}]}]
            )
        if request.url.path == "/api/courses/ended":
            return httpx.Response(200, json={"years": []})
        assert "submissions" in request.url.path
        return httpx.Response(
            200,
            json={
                "submissions": [
                    {"id": 1, "message": "Done", "submitted": True},
                    {"id": 2, "message": "Todo", "submitted": False},
                ]
            },
        )

    client_factory(monkeypatch, handler)
    assert main(["--json", "assignments", "--unsubmitted"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["title"] for r in rows] == ["Todo"]


def test_json_flag_after_subcommand(monkeypatch, capsys):
    def handler(request):
        if request.url.path == "/api/courses/v3":
            return httpx.Response(
                200, json=[{"courses": [{"course_id": 42, "name": "Math"}]}]
            )
        return httpx.Response(200, json={"years": []})

    client_factory(monkeypatch, handler)
    assert main(["courses", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out[0]["course_id"] == 42


def test_export_emits_json(monkeypatch, capsys, tmp_path):
    def handler(request):
        assert request.url.path in ("/api/notes/7", "/api/notes/7/export")
        return httpx.Response(200, content=archive())

    client_factory(monkeypatch, handler)
    target = tmp_path / "out.zip"
    assert main(["export", "7", "--format", "zip", "-o", str(target), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out == {"path": str(target)}
    assert target.read_bytes() == archive()
