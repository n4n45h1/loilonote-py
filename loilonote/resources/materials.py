"""Material folders, documents and search results."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..errors import ProtocolError
from ..models import Identifier
from ._common import Record, _object

if TYPE_CHECKING:
    from ..client import LoiLoNote


class MaterialDocumentRef(Record):
    __slots__ = ()


def _items(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ProtocolError("Expected a material resource list")
    return [_object(item) for item in value]


class MaterialFolderRef(Record):
    __slots__ = ()

    @property
    def documents(self) -> list[MaterialDocumentRef]:
        return [
            MaterialDocumentRef(item) for item in _items(self.raw.get("documents", []))
        ]

    @property
    def subfolders(self) -> list[MaterialFolderRef]:
        return [
            MaterialFolderRef(item) for item in _items(self.raw.get("subfolders", []))
        ]


class MaterialSearchResults(MaterialFolderRef):
    """Search result envelope with documents and subfolders."""

    __slots__ = ()


class Materials:
    def __init__(self, client: LoiLoNote) -> None:
        self._client = client

    def get(self, group_id: Identifier) -> MaterialFolderRef:
        return MaterialFolderRef(_object(self._client.get_material_folder(group_id)))

    def download(self, document_id: Identifier) -> bytes:
        return self._client.download_document(document_id)

    def download_asset(self, asset_id: Identifier) -> bytes:
        return self._client.download_asset(asset_id)

    def search(self, text_query: str) -> MaterialSearchResults:
        return MaterialSearchResults(_object(self._client.search_materials(text_query)))
