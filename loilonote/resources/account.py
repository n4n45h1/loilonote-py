"""Account resource operations."""

from __future__ import annotations

from collections.abc import Mapping

from .._internal.client import APIClient
from ..models import JSONValue


class Account:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def change_password(
        self,
        *,
        old_password: str,
        new_password: str,
        new_password_confirmation: str,
        language: str,
    ) -> JSONValue:
        """POST /users/password."""
        return self._api.change_password(
            old_password=old_password,
            new_password=new_password,
            new_password_confirmation=new_password_confirmation,
            language=language,
        )

    def update_web_password(self, *, payload: Mapping[str, JSONValue]) -> JSONValue:
        """POST /password."""
        return self._api.web_update_password(payload=payload)

    def link_preview(self, *, url: str) -> JSONValue:
        """POST /ogp."""
        return self._api.get_ogp_metadata(url=url)
