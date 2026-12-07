"""Material folders, documents and search results."""

from __future__ import annotations

from typing import Any

from .._internal.client import APIClient
from ..exceptions import ProtocolError
from ..models import Identifier, JSONValue
from ._common import Record, _object, _provided


class MaterialDocument(Record):
    __slots__ = ()


def _items(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ProtocolError("Expected a material resource list")
    return [_object(item) for item in value]


class MaterialFolder(Record):
    __slots__ = ()

    @property
    def documents(self) -> list[MaterialDocument]:
        return [
            MaterialDocument(item) for item in _items(self.raw.get("documents", []))
        ]

    @property
    def subfolders(self) -> list[MaterialFolder]:
        return [
            MaterialFolder(item) for item in _items(self.raw.get("subfolders", []))
        ]


class MaterialSearchResults(MaterialFolder):
    """Search result envelope with documents and subfolders."""

    __slots__ = ()


class Materials:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def get(self, group_id: Identifier) -> MaterialFolder:
        return MaterialFolder(_object(self._api.get_material_folder(group_id)))

    def download(self, document_id: Identifier) -> bytes:
        return self._api.download_document(document_id)

    def search(self, query: str, *, timeout: float = 15.0) -> MaterialSearchResults:
        return MaterialSearchResults(
            _object(self._api.search_materials(query, timeout=timeout))
        )

    def list_shared_subjects(
        self,
        course_id: Identifier,
        *,
        next_page_key: str | None = None,
    ) -> JSONValue:
        """GET /courses/{course_id}/document_group_shared_subjects."""
        options = _provided(
            next_page_key=next_page_key,
        )
        return self._api.list_shared_material_subjects(course_id=course_id, **options)

    def path(self, group_id: Identifier) -> JSONValue:
        """GET /document_groups/{group_id}/path_info."""
        return self._api.get_material_folder_path(group_id=group_id)

    def list_trashed(
        self,
        *,
        root_group_id: Identifier,
        limit: int | None = None,
        next_page_key: str | None = None,
    ) -> JSONValue:
        """GET /document_groups/trash."""
        options = _provided(
            limit=limit,
            next_page_key=next_page_key,
        )
        return self._api.list_trashed_material_folders(
            root_group_id=root_group_id,
            **options,
        )

    def create(self, group_id: Identifier, *, name: str) -> JSONValue:
        """POST /document_groups/{group_id}/new_subfolder."""
        return self._api.create_material_folder(group_id=group_id, name=name)

    def rename(self, group_id: Identifier, *, name: str) -> JSONValue:
        """POST /document_groups/{group_id}/rename."""
        return self._api.rename_material_folder(group_id=group_id, name=name)

    def restore(self, group_id: Identifier, *, restore_to: JSONValue) -> JSONValue:
        """POST /document_groups/{group_id}/restore."""
        return self._api.restore_material_folder(
            group_id=group_id,
            restore_to=restore_to,
        )

    def copy(
        self,
        *,
        document_group_ids: list[Identifier],
        destination: JSONValue,
    ) -> JSONValue:
        """POST /document_groups/copy."""
        return self._api.copy_material_folders(
            document_group_ids=document_group_ids,
            destination=destination,
        )

    def move(
        self,
        *,
        document_group_ids: list[Identifier],
        destination: JSONValue,
    ) -> JSONValue:
        """POST /document_groups/move."""
        return self._api.move_material_folders(
            document_group_ids=document_group_ids,
            destination=destination,
        )

    def delete(self, *, document_group_ids: list[Identifier]) -> JSONValue:
        """POST /document_groups/delete."""
        return self._api.delete_material_folders(document_group_ids=document_group_ids)

    def add_asset(
        self,
        *,
        group_id: Identifier,
        asset: JSONValue,
        name: str,
    ) -> JSONValue:
        """POST /documents/assets."""
        return self._api.add_asset_to_material_box(
            group_id=group_id,
            asset=asset,
            name=name,
        )
