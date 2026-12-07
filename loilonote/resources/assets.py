"""Assets resource operations."""

from __future__ import annotations

from .._internal.client import APIClient
from ..models import Identifier, JSONValue
from ._common import _provided


class Assets:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def download(self, asset_id: Identifier) -> bytes:
        """GET /assets/{asset_id}."""
        return self._api.download_asset(asset_id=asset_id)

    def get(self, asset_id: Identifier) -> JSONValue:
        """GET /assets/{asset_id}/info."""
        return self._api.get_asset_info(asset_id=asset_id)

    def metadata(self, asset_id: Identifier) -> JSONValue:
        """GET /assets/{asset_id}/metadata."""
        return self._api.get_asset_metadata(asset_id=asset_id)

    def page_metadata(self, asset_id: Identifier, index: int) -> JSONValue:
        """GET /assets/{asset_id}/metadata/{index}."""
        return self._api.get_asset_page_metadata(asset_id=asset_id, index=index)

    def thumbnail(self, asset_id: Identifier, index: int, size: str) -> bytes:
        """GET /assets/{asset_id}/thumbnail/{index}/{size}."""
        return self._api.get_asset_thumbnail(asset_id=asset_id, index=index, size=size)

    def upload_file(
        self,
        *,
        extension: str,
        content: bytes,
        content_type: str | None = None,
    ) -> JSONValue:
        """POST /generic_files."""
        options = _provided(
            content_type=content_type,
        )
        return self._api.upload_generic_file(
            extension=extension,
            content=content,
            **options,
        )

    def create(
        self,
        *,
        generic_file_id: Identifier,
        page_count: int,
        metadata: JSONValue,
        thumbnails: JSONValue,
    ) -> JSONValue:
        """POST /assets."""
        return self._api.create_asset(
            generic_file_id=generic_file_id,
            page_count=page_count,
            metadata=metadata,
            thumbnails=thumbnails,
        )

    def update(
        self,
        asset_id: Identifier,
        *,
        metadata: JSONValue,
        thumbnails: JSONValue,
    ) -> JSONValue:
        """PUT /assets/{asset_id}/metadata_and_thumbnails."""
        return self._api.update_asset_metadata(
            asset_id=asset_id,
            metadata=metadata,
            thumbnails=thumbnails,
        )
