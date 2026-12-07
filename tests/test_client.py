import json
from base64 import b64encode
from urllib.parse import parse_qs, quote

import httpx
import pytest

from loilonote import (
    APIError,
    AuthenticationError,
    ForbiddenError,
    ProtocolError,
    RateLimitError,
    Session,
    SessionExpiredError,
    UnauthorizedError,
    Upload,
)
from loilonote._internal.client import APIClient

TOKEN = "unit-token"


@pytest.mark.parametrize("ids", [[42, 43], (42, 43), "[42,43]"])
def test_get_courses_attributes_sends_one_json_array_query_parameter(ids):
    def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/api/courses/attributes"
        assert request.url.params.get_list("ids") == ["[42,43]"]
        return httpx.Response(200, json={"courses": [], "extra": True})

    with APIClient(Session(TOKEN), transport=httpx.MockTransport(handler)) as client:
        assert client.get_courses_attributes(ids=ids)["extra"]


def test_screen_sharing_state_distinguishes_inactive_from_errors():
    def handler(request):
        assert request.method == "GET"
        assert request.url.params["auth_token"] == TOKEN
        if request.url.path == "/api/courses/1/screen_sharing":
            return httpx.Response(404)
        if request.url.path == "/api/courses/2/screen_sharing":
            return httpx.Response(200, json={"type": "start"})
        if request.url.path == "/api/courses/3/screen_sharing":
            return httpx.Response(403)
        assert request.url.path == "/api/courses/1/screen_sharing/missing/ready"
        return httpx.Response(404)

    with APIClient(Session(TOKEN), transport=httpx.MockTransport(handler)) as client:
        assert client.get_screen_sharing_state(1) is None
        assert client.get_screen_sharing_state(2) == {"type": "start"}
        with pytest.raises(ForbiddenError):
            client.get_screen_sharing_state(3)
        with pytest.raises(APIError, match="404"):
            client.get_screen_sharing_readiness(1, "missing")


def bootstrap(token=TOKEN):
    state = {
        "authToken": token,
        "lnsEndpoint": "https://n.loilo.tv",
        "locale": "ja-JP",
        "userInfo": {
            "app_endpoints": [
                {"app_id": "loilonote-quiz", "endpoint": "quiz.loilonote.app"}
            ]
        },
    }
    encoded = b64encode(quote(json.dumps(state), safe="").encode()).decode()
    return f'<div id="initial-state" data-json="{encoded}"></div>'


def test_core_read_query_defaults_and_preserves_extra_response_fields():
    def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/api/notes/v2"
        assert dict(request.url.params) == {
            "auth_token": TOKEN,
            "course_id": "42",
            "order_by": "update_time_asc",
            "limit": "1",
            "next_page_key": "cursor",
        }
        assert "cookie" not in request.headers
        return httpx.Response(200, json={"notes": [{"name": "Test"}], "other": True})

    session = Session(auth_token=TOKEN, cookie="connect.sid=unit-cookie")
    with APIClient(session, transport=httpx.MockTransport(handler)) as client:
        assert client.list_notes(course_id=42, limit=1, next_page_key="cursor")["other"]
        assert "Live read verified" in client.list_notes.__doc__


@pytest.mark.parametrize(
    ("method", "path", "placement"),
    [
        ("rename_document", "/api/documents/9/rename", "form"),
        ("add_note_permissions", "/api/notes/9/members", "json"),
        ("rename_note", "/api/notes/9/rename", "multipart"),
        ("submit_document", "/api/courses/9/submissions/8/v2", "multipart"),
        ("upload_generic_file", "/api/generic_files", "raw"),
        ("delete_note", "/api/notes/9", "query"),
    ],
)
def test_auth_token_placement_and_body(method, path, placement):
    def handler(request):
        assert request.url.path == path
        if placement == "form":
            assert parse_qs(request.content.decode()) == {
                "name": ["Renamed"],
                "auth_token": [TOKEN],
            }
        elif placement == "json":
            assert json.loads(request.content) == {
                "permissions": '[{"user_id":1}]',
                "auth_token": TOKEN,
            }
        elif placement == "multipart":
            assert TOKEN.encode() in request.content
            assert b'name="auth_token"' in request.content
            if method == "submit_document":
                assert b'name="data"; filename="x.lndoc"' in request.content
                assert b'name="annotation_thumbnails"' in request.content
            else:
                assert b'name="id"\r\n\r\n9' in request.content
        else:
            assert request.url.params["auth_token"] == TOKEN
            if placement == "raw":
                assert request.url.params["extension"] == ".png"
                assert request.content == b"binary"
                assert request.headers["content-type"] == "image/png"
        if placement not in {"raw", "query"}:
            assert "auth_token" not in request.url.params
        return httpx.Response(200, json={})

    with APIClient(Session(TOKEN), transport=httpx.MockTransport(handler)) as client:
        calls = {
            "rename_document": lambda: client.rename_document(9, name="Renamed"),
            "add_note_permissions": lambda: client.add_note_permissions(
                9, permissions=[{"user_id": 1}]
            ),
            "rename_note": lambda: client.rename_note(9, name="Renamed"),
            "submit_document": lambda: client.submit_document(
                9,
                8,
                data=Upload("x.lndoc", b"archive"),
                thumbnails=[],
                annotation_thumbnails=[],
            ),
            "upload_generic_file": lambda: client.upload_generic_file(
                extension=".png",
                content=b"binary",
                content_type="image/png",
            ),
            "delete_note": lambda: client.delete_note(9),
        }
        assert "Not live verified" in getattr(client, method).__doc__
        calls[method]()


def test_cookie_bootstrap_and_same_origin_cookie_routing():
    def handler(request):
        if request.url.host == "loilonote.app":
            assert request.headers["cookie"] == "connect.sid=unit-cookie"
            assert "auth_token" not in request.url.params
            if request.url.path == "/_/":
                return httpx.Response(200, text=bootstrap())
            assert request.url.path == "/api/ogp"
            assert json.loads(request.content) == {"url": "https://example.com"}
            return httpx.Response(200, json={"page": {"title": "Example"}})
        assert (
            "cookie" not in request.headers
            and request.url.params["auth_token"] == TOKEN
        )
        return httpx.Response(200, json=[])

    with APIClient(
        Session(cookie="connect.sid=unit-cookie"),
        transport=httpx.MockTransport(handler),
    ) as client:
        assert client.list_courses() == []
        assert client.get_ogp_metadata(url="https://example.com") == {
            "title": "Example"
        }


COOKIE_EDITOR_EXPORT = [
    {"domain": "example.com", "path": "/", "name": "connect.sid", "value": "foreign"},
    {
        "domain": "loilonote.app",
        "path": "/other",
        "name": "connect.sid",
        "value": "scoped",
    },
    {"domain": "loilonote.app", "path": "/", "name": "other", "value": "unrelated"},
    {
        "domain": ".loilonote.app",
        "path": "/",
        "name": "connect.sid",
        "value": "unit%2Fcookie",
    },
]
NETSCAPE_EXPORT = (
    "# Netscape HTTP Cookie File\n"
    "example.com\tFALSE\t/\tTRUE\t0\tconnect.sid\tforeign\n"
    "loilonote.app\tFALSE\t/other\tTRUE\t0\tconnect.sid\tscoped\n"
    "loilonote.app\tFALSE\t/\tTRUE\t0\tother\tunrelated\n"
    "#HttpOnly_loilonote.app\tFALSE\t/\tTRUE\t0\tconnect.sid\tunit%2Fcookie\n"
)


@pytest.mark.parametrize(
    "cookies",
    [
        "Cookie: unrelated=secret; connect.sid=unit%2Fcookie",
        "unrelated=secret; connect.sid=unit%2Fcookie",
        {"unrelated": "secret", "connect.sid": "unit%2Fcookie"},
        None,
        "curl 'https://loilonote.app/_/' " + "\\" + "\n"
        "  -H 'cookie: unrelated=secret; connect.sid=unit%2Fcookie' "
        "-H 'authorization: Bearer unrelated'",
        "curl 'https://loilonote.app/_/' -b 'unrelated=secret; connect.sid=unit%2Fcookie'",
        json.dumps(COOKIE_EDITOR_EXPORT),
        COOKIE_EDITOR_EXPORT,
        NETSCAPE_EXPORT,
        NETSCAPE_EXPORT.split("\n", 1)[1],
    ],
)
def test_from_cookies_bootstraps_once_without_forwarding_other_cookies(
    cookies, monkeypatch
):
    monkeypatch.setenv("LOILO_COOKIE", "connect.sid=unit%2Fcookie")
    requests = []

    def handler(request):
        requests.append(request.url.path)
        if request.url.path == "/_/":
            assert request.url.host == "loilonote.app"
            assert request.headers["cookie"] == "connect.sid=unit%2Fcookie"
            return httpx.Response(200, text=bootstrap())
        assert request.url.host == "n.loilo.tv"
        assert request.url.params["auth_token"] == TOKEN
        assert "cookie" not in request.headers
        if request.url.path == "/api/notes/8":
            return httpx.Response(200, content=b"note")
        return httpx.Response(200, json=[])

    with APIClient.from_cookies(
        cookies, transport=httpx.MockTransport(handler)
    ) as client:
        assert client.list_courses() == []
        assert client.download_note(8) == b"note"
    assert requests == ["/_/", "/api/courses/v3", "/api/notes/8"]


@pytest.mark.parametrize(
    "cookies, message",
    [
        ({"unrelated": "secret"}, "Missing LoiLo cookie: connect.sid"),
        ("connect.sid=secret; connect.sid=other", "Invalid or duplicate LoiLo cookie"),
        ({"connect.sid": "secret\r\nX-Extra: 1"}, "Invalid or duplicate LoiLo cookie"),
        ("connect.sid=secret\nX-Extra: 1", "Expected a single Cookie header"),
        ("curl example.com -b 'connect.sid=secret'", "Expected Copy as cURL"),
        (
            "curl 'https://loilonote.app.evil.example' -b 'connect.sid=secret'",
            "Expected Copy as cURL",
        ),
        ("curl 'https://loilonote.app/_/' -b /tmp/secret", "Expected a Cookie header"),
        (
            "curl 'https://loilonote.app/_/' -b 'connect.sid=secret",
            "Invalid Copy as cURL",
        ),
        ('[{"value":"secret"', "Invalid Cookie-Editor JSON"),
        (json.dumps(COOKIE_EDITOR_EXPORT[:3]), "Missing LoiLo cookie"),
        ("# Netscape HTTP Cookie File\nsecret\tFALSE", "Invalid Netscape cookies.txt"),
        (NETSCAPE_EXPORT.rsplit("\n", 2)[0], "Missing LoiLo cookie"),
    ],
)
def test_from_cookies_rejects_invalid_input_without_echoing_values(cookies, message):
    with pytest.raises(AuthenticationError, match=message) as error:
        APIClient.from_cookies(cookies)
    assert "secret" not in str(error.value)


def test_from_cookies_reports_login_redirect_without_following_it():
    def handler(request):
        assert request.url.path == "/_/"
        return httpx.Response(303, headers={"Location": "/login?backTo=%2F"})

    with APIClient.from_cookies(
        "connect.sid=unit-cookie", transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(SessionExpiredError, match="requires a new login"):
            client.list_courses()


def test_cookie_bootstrap_preserves_explicit_auxiliary_endpoints():
    def handler(request):
        if request.url.path == "/_/":
            return httpx.Response(200, text=bootstrap())
        if request.url.path == "/api/apps/authenticate":
            assert parse_qs(request.content.decode()) == {
                "app_id": ["loilonote-attendance"],
                "auth_token": [TOKEN],
            }
            return httpx.Response(
                200,
                json={
                    "app_token": "unit-app-token",
                    "expired_at": "2999-01-01T00:00:00Z",
                },
            )
        assert request.url.host == "attendance.loilonote.app"
        assert request.url.path == "/api/attendance/9/cover"
        assert request.headers["x-loilo-app-token"] == "unit-app-token"
        return httpx.Response(200, json={"title": "Example"})

    session = Session(
        cookie="connect.sid=unit-cookie",
        app_endpoints={"loilonote-attendance": "https://attendance.loilonote.app"},
    )
    with APIClient(session, transport=httpx.MockTransport(handler)) as client:
        assert client.get_attendance_cover(9) == {"title": "Example"}
        assert client.app_endpoints["loilonote-quiz"] == "https://quiz.loilonote.app"


def test_native_login_round_trip_uses_csrf_and_rotated_cookie():
    def handler(request):
        if request.url.path == "/login/lns":
            return httpx.Response(
                200,
                headers={"Set-Cookie": "connect.sid=before; Path=/; Secure"},
                text='<form action="/login/auth" method="POST">'
                '<input name="_csrf" value="unit-csrf"><input name="back_to" value="/"></form>',
            )
        if request.url.path == "/login/auth":
            assert request.headers["cookie"] == "connect.sid=before"
            assert parse_qs(request.content.decode()) == {
                "_csrf": ["unit-csrf"],
                "back_to": ["/"],
                "school_code": ["school"],
                "user": ["user"],
                "password": ["unit-password"],
            }
            return httpx.Response(
                302,
                headers={
                    "Location": "/",
                    "Set-Cookie": "connect.sid=after; Path=/; Secure",
                },
            )
        if request.url.path == "/_/":
            assert request.headers["cookie"] == "connect.sid=after"
            return httpx.Response(200, text=bootstrap())
        assert request.url.params["auth_token"] == TOKEN
        return httpx.Response(200, json=[])

    with APIClient.from_native_login(
        "school", "user", "unit-password", transport=httpx.MockTransport(handler)
    ) as client:
        assert client.list_courses() == []


def test_aux_app_authentication_keeps_tokens_partitioned_and_reuses_live_token():
    requests = []

    def handler(request):
        requests.append(request)
        if request.url.path == "/api/apps/authenticate":
            assert parse_qs(request.content.decode()) == {
                "auth_token": [TOKEN],
                "app_id": ["loilonote-quiz"],
            }
            return httpx.Response(
                200,
                json={
                    "app_token": "unit-app-token",
                    "expired_at": "2999-01-01T00:00:00Z",
                },
            )
        assert request.url.host == "quiz.loilonote.app"
        assert "auth_token" not in request.url.params
        assert request.headers["x-loilo-app-token"] == "unit-app-token"
        assert request.headers["x-loilo-lns-endpoint"] == "https://n.loilo.tv"
        assert request.headers["x-loilo-language-type"] == "ja"
        return httpx.Response(200, json={"title": "Example"})

    session = Session(
        TOKEN, app_endpoints={"loilonote-quiz": "https://quiz.loilonote.app"}
    )
    with APIClient(session, transport=httpx.MockTransport(handler)) as client:
        assert client.get_quiz_cover(1) == {"title": "Example"}
        assert client.get_quiz_cover(2) == {"title": "Example"}
    assert len(requests) == 3


def test_binary_redirect_does_not_forward_credentials_and_parses_revision():
    def handler(request):
        if request.url.host == "n.loilo.tv":
            assert request.url.params["auth_token"] == TOKEN
            return httpx.Response(
                302,
                headers={
                    "Location": "https://storage.example.com/file?loilo_note_revision=rev"
                },
            )
        assert request.url.params["loilo_note_revision"] == "rev"
        assert (
            "auth_token" not in request.url.params and "cookie" not in request.headers
        )
        return httpx.Response(200, content=b"archive")

    with APIClient(
        Session(TOKEN, cookie="connect.sid=unit-cookie"),
        transport=httpx.MockTransport(handler),
    ) as client:
        result = client.download_note_snapshot(1, protocol_version="2")
    assert result.content == b"archive" and result.revision == "rev"


@pytest.mark.parametrize(
    ("status", "error"),
    [(401, UnauthorizedError), (403, ForbiddenError), (429, RateLimitError)],
)
def test_http_errors_omit_payload_and_tokens(status, error):
    transport = httpx.MockTransport(
        lambda _: httpx.Response(status, text="unit-private-response")
    )
    with (
        APIClient(Session(TOKEN), transport=transport) as client,
        pytest.raises(error) as raised,
    ):
        client.get_user(1234)
    assert str(raised.value) == f"GET /api/users/{{user_id}}: HTTP {status}"
    assert raised.value.status_code == status


def test_notes_head_and_protocol_validation():
    transport = httpx.MockTransport(
        lambda _: httpx.Response(200, headers={"LoiLo-Note-Version": "42"})
    )
    with APIClient(Session(TOKEN), transport=transport) as client:
        assert client.get_note_headers(10).version == 42
        with pytest.raises(ProtocolError):
            client.list_courses()
        with pytest.raises(TypeError, match="course_id"):
            client.list_notes()
        with pytest.raises(ValueError, match="Invalid path"):
            client.get_note_headers("../x")


def test_rejects_untrusted_origin_and_does_not_display_token():
    assert TOKEN not in repr(Session(TOKEN))
    with pytest.raises(ValueError, match="first-party"):
        Session(TOKEN, api_origin="https://n.loilo.tv.example.com")
    with pytest.raises(ValueError, match="local"):
        APIClient.from_browser("http://example.com:9222")
    with pytest.raises(AuthenticationError):
        Session()
