import json
from contextlib import contextmanager

import pytest

from loilonote import Session, TransportError
from loilonote._internal import realtime
from loilonote._internal.client import APIClient


@pytest.mark.parametrize("materials", [False, True])
def test_search_protocol_uses_request_ids_and_the_correct_response_shape(
    monkeypatch, materials
):
    expected = {"documents": [], "subfolders": []} if materials else {"hits": []}

    class Socket:
        sent = {}
        received = 0

        def send(self, message):
            self.sent = json.loads(message)
            assert self.sent["text_query"] == "unit-search"
            assert self.sent.get("include_shared") == (None if materials else True)

        def recv(self, timeout):
            assert timeout > 0
            self.received += 1
            request_id = "different" if self.received == 1 else self.sent["request_id"]
            return json.dumps({"request_id": request_id, **expected})

    @contextmanager
    def websocket(_, service, path, timeout, params):
        assert service == "loilonote-search"
        assert path == ("/api/documents" if materials else "/api/notes")
        assert params == ({"include_shared_subjects": "true"} if materials else None)
        yield Socket()

    monkeypatch.setattr(realtime, "_websocket", websocket)
    with APIClient(Session("unit-token")) as client:
        if materials:
            result = client.search_materials("unit-search")
            assert {key: result[key] for key in expected} == expected
        else:
            assert client.search_notes("unit-search") == []


def test_notifications_use_subscription_messages(monkeypatch):
    sent = []

    class Socket:
        def send(self, message):
            sent.append(json.loads(message))

        def recv(self, timeout):
            assert timeout == 1
            return '{"action":"note_updated"}'

    @contextmanager
    def websocket(_, service, path, timeout):
        assert service == "loilonote-push"
        assert path == "/notification"
        yield Socket()

    monkeypatch.setattr(realtime, "_websocket", websocket)
    with (
        APIClient(Session("unit-token")) as client,
        client.connect_notifications() as notifications,
    ):
        notifications.subscribe("/notes/1")
        assert notifications.receive(timeout=1) == {"action": "note_updated"}
        notifications.unsubscribe("/notes/1")
    assert sent == [
        {"type": "subscribe", "channel": "/notes/1"},
        {"type": "unsubscribe", "channel": "/notes/1"},
    ]


def test_notification_timeout_can_be_caught_without_leaving_subscription(monkeypatch):
    replies = iter([None, '{"action":"note_updated"}'])

    class Socket:
        def recv(self, timeout):
            assert timeout == 1
            message = next(replies)
            if message is None:
                raise TimeoutError
            return message

    @contextmanager
    def websocket(_, service, path, timeout):
        yield Socket()

    monkeypatch.setattr(realtime, "_websocket", websocket)
    with (
        APIClient(Session("unit-token")) as client,
        client.connect_notifications() as notifications,
    ):
        with pytest.raises(TransportError, match="receive timed out"):
            notifications.receive(timeout=1)
        assert notifications.receive(timeout=1) == {"action": "note_updated"}
