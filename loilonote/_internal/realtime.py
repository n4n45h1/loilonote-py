from __future__ import annotations

import json
import logging
import time
import uuid
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any, Iterator, Mapping
from urllib.parse import urlencode

from ..exceptions import ProtocolError, TransportError

if TYPE_CHECKING:
    from .client import APIClient


def _private_logger() -> logging.Logger:
    return logging.Logger("loilonote.realtime", level=logging.CRITICAL + 1)


@contextmanager
def _websocket(
    client: APIClient,
    service: str,
    path: str,
    timeout: float,
    params: Mapping[str, str] | None = None,
) -> Iterator[Any]:
    try:
        from websockets.exceptions import WebSocketException
        from websockets.sync.client import connect
    except ImportError:
        raise ImportError("Install loilonote-py[realtime] to use WebSockets") from None
    origin = client._app_origin(service)
    query = urlencode({**(params or {}), "app_token": client._get_app_token(service)})
    try:
        with connect(
            "wss://" + origin.removeprefix("https://") + path + "?" + query,
            open_timeout=timeout,
            proxy=None,
            logger=_private_logger(),
        ) as socket:
            yield socket
    except (OSError, WebSocketException):
        raise TransportError("LoiLo WebSocket request failed") from None


def search(client: APIClient, text: str, *, materials: bool, timeout: float) -> Any:
    request_id = str(uuid.uuid4())
    message = {"text_query": text, "request_id": request_id}
    path = "/api/documents" if materials else "/api/notes"
    params = {"include_shared_subjects": "true"} if materials else None
    if not materials:
        message.update(include_shared=True, default=not text)
    with _websocket(client, "loilonote-search", path, timeout, params) as socket:
        socket.send(json.dumps(message))
        deadline = time.monotonic() + timeout
        while (remaining := deadline - time.monotonic()) > 0:
            try:
                result = json.loads(socket.recv(timeout=remaining))
            except ValueError:
                raise ProtocolError("Invalid LoiLo WebSocket JSON") from None
            if not isinstance(result, dict) or result.get("request_id") != request_id:
                continue
            if not materials and isinstance(result.get("hits"), list):
                return result["hits"]
            if materials and all(
                isinstance(result.get(key), list) for key in ("documents", "subfolders")
            ):
                return result
            raise ProtocolError("Invalid LoiLo search response")
    raise TransportError("LoiLo search timed out")


class Notifications:
    """A JSON push stream for LoiLo course, note, or note-group channels."""

    def __init__(self, socket: Any) -> None:
        self._socket = socket

    def subscribe(self, channel: str) -> None:
        self._socket.send(json.dumps({"type": "subscribe", "channel": channel}))

    def unsubscribe(self, channel: str) -> None:
        self._socket.send(json.dumps({"type": "unsubscribe", "channel": channel}))

    def receive(self, *, timeout: float | None = None) -> dict[str, Any]:
        try:
            message = self._socket.recv(timeout=timeout)
        except TimeoutError:
            raise TransportError("LoiLo notification receive timed out") from None
        try:
            result = json.loads(message)
        except ValueError:
            raise ProtocolError("Invalid LoiLo notification JSON") from None
        if not isinstance(result, dict):
            raise ProtocolError("Invalid LoiLo notification message")
        return result


@contextmanager
def connect_notifications(
    client: APIClient, *, timeout: float
) -> Iterator[Notifications]:
    with _websocket(client, "loilonote-push", "/notification", timeout) as socket:
        yield Notifications(socket)


@contextmanager
def connect_share(
    client: APIClient, scope: str, room: Mapping[str, int | str]
) -> Iterator[Any]:
    room_keys = {"course": "course_id", "note": "note_id"}
    if scope not in room_keys or room.keys() != {room_keys.get(scope)}:
        raise ValueError(
            "Use a course scope with course_id or a note scope with note_id"
        )
    try:
        import socketio
    except ImportError:
        raise ImportError("Install loilonote-py[realtime] to use Socket.IO") from None

    origin = client._app_origin("loilonote-share")
    query = urlencode(
        {
            scope + "Id": room[room_keys[scope]],
            "appToken": client._get_app_token("loilonote-share"),
        }
    )
    logger = _private_logger()
    socket = socketio.Client(reconnection=False, logger=logger, engineio_logger=logger)
    try:
        socket.connect(
            origin + "?" + query, transports=["websocket"], namespaces=["/" + scope]
        )
    except (OSError, socketio.exceptions.SocketIOError):
        raise TransportError("LoiLo share connection failed") from None
    try:
        yield socket
    finally:
        socket.disconnect()
