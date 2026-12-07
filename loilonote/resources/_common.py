"""Shared resource decoding and pagination."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

from ..errors import ProtocolError
from ..models import Identifier


def _id(value: Any) -> Identifier:
    if type(value) not in (int, str) or value == "":
        raise ProtocolError("Resource response is missing a valid ID")
    return value


def _name(raw: Mapping[str, Any]) -> str | None:
    value = raw.get("name")
    return value if isinstance(value, str) else None


def _object(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProtocolError("Expected a JSON resource object")
    return value


def _pages(
    fetch: Callable[..., Any],
    key: str,
    *,
    page_size: int,
    max_items: int | None,
) -> Iterator[dict[str, Any]]:
    if type(page_size) is not int or page_size < 1:
        raise ValueError("page_size must be a positive integer")
    if max_items is not None and (type(max_items) is not int or max_items < 0):
        raise ValueError("max_items must be a non-negative integer")
    if max_items == 0:
        return
    cursor = None
    seen: set[str] = set()
    count = 0
    while True:
        limit = page_size if max_items is None else min(page_size, max_items - count)
        page = _object(fetch(limit=limit, next_page_key=cursor))
        items = page.get(key)
        if not isinstance(items, list):
            raise ProtocolError("Expected a paginated resource list")
        for item in items:
            yield _object(item)
            count += 1
            if max_items is not None and count >= max_items:
                return
        cursor = page.get("next_page_key")
        if cursor is None or cursor == "":
            return
        if not isinstance(cursor, str) or cursor in seen:
            raise ProtocolError("Invalid or repeated pagination cursor")
        seen.add(cursor)


@dataclass(frozen=True, slots=True, eq=False)
class Record(Mapping[str, Any]):
    """A response object with attribute access and the original fields."""

    raw: Mapping[str, Any] = field(repr=False)

    @property
    def id(self) -> Identifier | None:
        value = self.raw.get("id")
        return value if type(value) in (int, str) else None

    @property
    def name(self) -> str | None:
        return _name(self.raw)

    def __getitem__(self, key: str) -> Any:
        return self.raw[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self.raw)

    def __len__(self) -> int:
        return len(self.raw)
