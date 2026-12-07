"""Groups resource operations."""

from __future__ import annotations

from .._internal.client import APIClient
from ..models import Identifier, JSONValue


class Groups:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def list(self) -> JSONValue:
        """GET /user_groups."""
        return self._api.list_user_groups()

    def get(self, group_id: Identifier) -> JSONValue:
        """GET /user_groups/{group_id}."""
        return self._api.get_user_group(group_id=group_id)

    def code(self, group_id: Identifier) -> JSONValue:
        """GET /user_groups/{group_id}/code."""
        return self._api.get_user_group_code(group_id=group_id)

    def find_by_code(self, code: str) -> JSONValue:
        """GET /user_groups/by_code/{code}."""
        return self._api.get_user_group_by_code(code=code)

    def create(self, *, name: str) -> JSONValue:
        """POST /user_groups."""
        return self._api.create_user_group(name=name)

    def join(self, group_id: Identifier, *, code: str) -> JSONValue:
        """POST /user_groups/{group_id}/join/v2."""
        return self._api.join_user_group(group_id=group_id, code=code)

    def delete(self, group_id: Identifier) -> JSONValue:
        """DELETE /user_groups/{group_id}."""
        return self._api.delete_user_group(group_id=group_id)
