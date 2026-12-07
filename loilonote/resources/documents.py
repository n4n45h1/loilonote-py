"""Documents resource operations."""

from __future__ import annotations

from .._internal.client import APIClient
from ..models import Download, Identifier, JSONValue, Upload
from ._common import _provided


class Documents:
    def __init__(self, api: APIClient) -> None:
        self._api = api

    def path(self, document_id: Identifier) -> JSONValue:
        """GET /documents/{document_id}/path_info."""
        return self._api.get_document_path(document_id=document_id)

    def list_trashed(
        self,
        *,
        root_group_id: Identifier,
        limit: int | None = None,
        next_page_key: str | None = None,
    ) -> JSONValue:
        """GET /documents/trash."""
        options = _provided(
            limit=limit,
            next_page_key=next_page_key,
        )
        return self._api.list_trashed_documents(root_group_id=root_group_id, **options)

    def download(self, document_id: Identifier) -> bytes:
        """GET /documents/{document_id}."""
        return self._api.download_document(document_id=document_id)

    def download_latest_edit(
        self,
        document_id: Identifier,
        *,
        protocol_version: str,
    ) -> Download:
        """GET /documents/{document_id}/latest_edit_snapshot."""
        return self._api.download_document_latest_edit(
            document_id=document_id,
            protocol_version=protocol_version,
        )

    def layer(
        self,
        document_id: Identifier,
        layer: str,
        index: int,
        *,
        after_generation: int,
    ) -> JSONValue:
        """GET /documents/{document_id}/{layer}/{index}."""
        return self._api.get_document_layer(
            document_id=document_id,
            layer=layer,
            index=index,
            after_generation=after_generation,
        )

    def layer_snapshot(
        self,
        document_id: Identifier,
        layer: str,
        snapshot_id: Identifier,
    ) -> JSONValue:
        """GET /documents/{document_id}/{layer}/snapshots/{snapshot_id}."""
        return self._api.get_document_layer_snapshot(
            document_id=document_id,
            layer=layer,
            snapshot_id=snapshot_id,
        )

    def layer_snapshot_page(
        self,
        document_id: Identifier,
        layer: str,
        snapshot_id: Identifier,
        index: int,
    ) -> JSONValue:
        """GET /documents/{document_id}/{layer}/snapshots/{snapshot_id}/{index}."""
        return self._api.get_document_layer_snapshot_page(
            document_id=document_id,
            layer=layer,
            snapshot_id=snapshot_id,
            index=index,
        )

    def thumbnail(self, document_id: Identifier, index: int, size: str) -> bytes:
        """GET /documents/{document_id}/thumbnail/{index}/{size}."""
        return self._api.get_document_thumbnail(
            document_id=document_id,
            index=index,
            size=size,
        )

    def snapshot_thumbnail(
        self,
        document_id: Identifier,
        snapshot_id: Identifier,
        index: int,
        size: str,
    ) -> bytes:
        """GET /documents/{document_id}/snapshots/{snapshot_id}/thumbnail/{index}/{size}."""
        return self._api.get_document_snapshot_thumbnail(
            document_id=document_id,
            snapshot_id=snapshot_id,
            index=index,
            size=size,
        )

    def annotation_thumbnail(
        self,
        document_id: Identifier,
        index: int,
        size: str,
    ) -> bytes:
        """GET /documents/{document_id}/annotation_layers/thumbnail/{index}/{size}."""
        return self._api.get_document_annotation_thumbnail(
            document_id=document_id,
            index=index,
            size=size,
        )

    def annotation_snapshot_thumbnail(
        self,
        document_id: Identifier,
        snapshot_id: Identifier,
        index: int,
        size: str,
    ) -> bytes:
        """GET /documents/{document_id}/annotation_layers/snapshots/{snapshot_id}/thumbnail/{index}/{size}."""
        return self._api.get_document_annotation_snapshot_thumbnail(
            document_id=document_id,
            snapshot_id=snapshot_id,
            index=index,
            size=size,
        )

    def rename(self, document_id: Identifier, *, name: str) -> JSONValue:
        """POST /documents/{document_id}/rename."""
        return self._api.rename_document(document_id=document_id, name=name)

    def restore(self, document_id: Identifier, *, restore_to: JSONValue) -> JSONValue:
        """POST /documents/{document_id}/restore."""
        return self._api.restore_document(
            document_id=document_id,
            restore_to=restore_to,
        )

    def copy(
        self,
        *,
        document_ids: list[Identifier],
        destination: JSONValue,
    ) -> JSONValue:
        """POST /documents/copy."""
        return self._api.copy_documents(
            document_ids=document_ids,
            destination=destination,
        )

    def move(
        self,
        *,
        document_ids: list[Identifier],
        destination: JSONValue,
    ) -> JSONValue:
        """POST /documents/move."""
        return self._api.move_documents(
            document_ids=document_ids,
            destination=destination,
        )

    def delete(self, *, document_ids: list[Identifier]) -> JSONValue:
        """POST /documents/delete."""
        return self._api.delete_documents(document_ids=document_ids)

    def import_archive(
        self,
        *,
        group_id: Identifier,
        file: Upload | bytes,
    ) -> JSONValue:
        """POST /documents/import."""
        return self._api.import_document(group_id=group_id, file=file)

    def export_archive(
        self,
        document_id: Identifier,
        *,
        assets: JSONValue | None = None,
    ) -> bytes:
        """POST /documents/{document_id}/export."""
        options = _provided(
            assets=assets,
        )
        return self._api.export_document(document_id=document_id, **options)

    def upload(
        self,
        *,
        group_id: Identifier,
        name: str,
        generic_file_id: Identifier,
        assets: JSONValue,
        thumbnails: JSONValue,
        annotation_thumbnails: JSONValue | None = None,
    ) -> JSONValue:
        """POST /documents/as_material/v2."""
        options = _provided(
            annotation_thumbnails=annotation_thumbnails,
        )
        return self._api.upload_material_document(
            group_id=group_id,
            name=name,
            generic_file_id=generic_file_id,
            assets=assets,
            thumbnails=thumbnails,
            **options,
        )

    def update_layer(
        self,
        document_id: Identifier,
        layer: str,
        index: int,
        *,
        version: int | None = None,
        ignore_base: bool | None = None,
        garbage: JSONValue | None = None,
        contents: JSONValue | None = None,
        canvas: JSONValue | None = None,
    ) -> JSONValue:
        """PATCH /documents/{document_id}/{layer}/{index}."""
        options = _provided(
            version=version,
            ignore_base=ignore_base,
            garbage=garbage,
            contents=contents,
            canvas=canvas,
        )
        return self._api.update_document_layer(
            document_id=document_id,
            layer=layer,
            index=index,
            **options,
        )

    def create_snapshot(
        self,
        document_id: Identifier,
        *,
        protocol_version: str,
        revision: JSONValue,
        file: Upload | bytes,
        outdated_thumbnails: JSONValue | None = None,
    ) -> JSONValue:
        """POST /documents/{document_id}/edit_snapshots."""
        options = _provided(
            outdated_thumbnails=outdated_thumbnails,
        )
        return self._api.create_document_edit_snapshot(
            document_id=document_id,
            protocol_version=protocol_version,
            revision=revision,
            file=file,
            **options,
        )

    def upload_thumbnail(
        self,
        document_id: Identifier,
        index: int,
        *,
        data: Upload | bytes,
        revision: JSONValue | None = None,
        generation: int | None = None,
    ) -> JSONValue:
        """POST /documents/{document_id}/thumbnail/{index}."""
        options = _provided(
            revision=revision,
            generation=generation,
        )
        return self._api.upload_document_thumbnail(
            document_id=document_id,
            index=index,
            data=data,
            **options,
        )

    def upload_annotation_thumbnail(
        self,
        document_id: Identifier,
        index: int,
        *,
        data: Upload | bytes,
        generation: int | None = None,
    ) -> JSONValue:
        """POST /documents/{document_id}/annotation_layers/thumbnail/{index}."""
        options = _provided(
            generation=generation,
        )
        return self._api.upload_document_annotation_thumbnail(
            document_id=document_id,
            index=index,
            data=data,
            **options,
        )
