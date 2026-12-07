"""Card structure and asset helpers for ordinary private notes."""

import math
import uuid
from copy import deepcopy
from typing import Literal

from .._internal.client import APIClient
from ..exceptions import ProtocolError
from ..models import Upload
from .note import (
    _asset_ids,
    _find_card,
    _pack_note,
    _position,
    _read_note,
    _validate_updater,
)

_Revision = tuple[Upload, int, list[str]]


def connect_cards(
    archive: bytes, from_id: str, to_id: str, *, updater_id: int, device_id: str
) -> _Revision:
    """Join two sibling cards without overwriting an existing connection."""
    note = _Cards(archive, updater_id, device_id)
    source, target = note.node(from_id), note.node(to_id)
    note.require_unfolded({from_id, to_id})
    if source[2] is not target[2] or to_id in note.chain(from_id, reverse=True):
        raise ValueError("Connection must join siblings without forming a cycle")
    if any(e["from"] == from_id or e["to"] == to_id for e in note.edges):
        raise ValueError("Connection endpoints are occupied")
    note.edges.append({"from": from_id, "to": to_id, "as_different_group": False})
    return note.pack()


def disconnect_cards(
    archive: bytes, from_id: str, to_id: str, *, updater_id: int, device_id: str
) -> _Revision:
    """Remove an ordinary connection between two cards."""
    note = _Cards(archive, updater_id, device_id)
    note.node(from_id)
    note.node(to_id)
    note.require_unfolded({from_id, to_id})
    for edge in note.edges:
        if (edge["from"], edge["to"]) == (from_id, to_id):
            note.edges.remove(edge)
            return note.pack()
    raise ValueError("Connection not found")


def nest_card(
    archive: bytes,
    card_id: str,
    parent_id: str | None,
    *,
    updater_id: int,
    device_id: str,
    position: tuple[float, float] | None = None,
    scale: float = 1,
) -> _Revision:
    """Move a disconnected card tree under another card, or back to the desk."""
    note = _Cards(archive, updater_id, device_id)
    node, siblings, _ = note.node(card_id)
    ids = _subtree_ids(node)
    if parent_id in ids:
        raise ValueError("A card cannot be nested under its own subtree")
    note.require_unfolded(ids)
    if any((e["from"] in ids) != (e["to"] in ids) for e in note.edges):
        raise ValueError("Disconnect the card from its siblings before nesting")
    destination = (
        note.data["tree_states"]
        if parent_id is None
        else note.node(parent_id)[0]["children"]
    )
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Scale must be finite and positive")
    if position is not None or scale != 1:
        note.transform(ids, card_id, position, scale)
    siblings.remove(node)
    destination.append(node)
    return note.pack()


def duplicate_card(
    archive: bytes,
    card_id: str,
    *,
    updater_id: int,
    device_id: str,
    position: tuple[float, float],
) -> _Revision:
    """Copy a card and its children, reusing existing binary assets."""
    note = _Cards(archive, updater_id, device_id)
    node, siblings, _ = note.node(card_id)
    ids = _subtree_ids(node)
    note.require_unfolded(ids)
    if any(layer.get("id") in ids for layer in note.data.get("annotations", [])):
        raise ValueError(
            "Duplicating cards with document annotation layers is unsupported"
        )
    if any(
        frame["id"] in ids and frame["type"] in {"quiz", "attendance"}
        for frame in note.data["frames"]
    ):
        raise ValueError(
            "Duplicating cards with quiz or attendance records is unsupported"
        )
    mapping = {old: note.new_id() for old in ids}
    for frame in list(note.data["frames"]):
        if frame["id"] in ids:
            copied = deepcopy(frame)
            copied["id"] = mapping[frame["id"]]
            note.data["frames"].append(copied)
    note.transform(set(mapping.values()), mapping[card_id], position, 1)
    siblings.append(_copy_tree(node, mapping))
    note.edges.extend(
        [
            dict(edge, **{"from": mapping[edge["from"]], "to": mapping[edge["to"]]})
            for edge in note.edges
            if edge["from"] in ids and edge["to"] in ids
        ]
    )
    return note.pack()


def delete_card(
    archive: bytes, card_id: str, *, updater_id: int, device_id: str
) -> _Revision:
    """Remove the target card, its children and their links from the note copy."""
    note = _Cards(archive, updater_id, device_id)
    node, siblings, _ = note.node(card_id)
    ids = _subtree_ids(node)
    note.require_unfolded(ids)
    siblings.remove(node)
    note.edges[:] = [
        e for e in note.edges if e["from"] not in ids and e["to"] not in ids
    ]
    note.data["frames"][:] = [f for f in note.data["frames"] if f["id"] not in ids]
    for key in ("pinned_items", "favorite_items", "annotations"):
        if key in note.data:
            note.data[key][:] = [
                item for item in note.data[key] if item["id"] not in ids
            ]
    return note.pack()


def download_card_asset(
    client: APIClient,
    archive: bytes,
    card_id: str,
    *,
    source: Literal["content", "drawn", "annotations", "naration", "bgm"] = "content",
) -> bytes:
    """Download stored asset bytes; this does not render the visible card."""
    if source not in {"content", "drawn", "annotations", "naration", "bgm"}:
        raise ValueError("Unknown card asset source")
    _, body, _, _, _ = _read_note(archive)
    card = _find_card(body, card_id)
    container = card["content"] if source == "content" else card["gadgets"].get(source)
    asset_id = ((container or {}).get("asset") or {}).get("remote_id")
    if not isinstance(asset_id, str) or not asset_id:
        raise ValueError("Card does not have an asset at the requested source")
    return client.download_asset(asset_id)


def export_note_archive(client: APIClient, note_id: str | int) -> bytes:
    """Export a private note with its assets, not a rendered PDF or image."""
    _, _, _, _, assets = _read_note(client.download_note(note_id))
    return client.export_note(note_id, assets=assets)


def add_asset_card(
    archive: bytes,
    asset_id: str,
    *,
    kind: Literal["picture", "pdf", "thinking_tool", "audio"],
    extension: str,
    author_id: int,
    author_name: str,
    device_id: str,
    position: tuple[float, float],
    size: tuple[float, float] = (1024, 768),
    duration: float = 5,
    page_index: int = 0,
) -> _Revision:
    """Add a card that references an already created asset in this account."""
    if kind not in {"picture", "pdf", "thinking_tool", "audio"}:
        raise ValueError("Unknown asset card kind")
    if not asset_id or not author_name or not extension.startswith("."):
        raise ValueError("Asset ID, extension and author name are required")
    width, height = size
    if not all(math.isfinite(v) and v > 0 for v in (width, height, duration)):
        raise ValueError("Card dimensions and duration must be finite and positive")
    if type(page_index) is not int or page_index < 0:
        raise ValueError("Page index must be a nonnegative integer")
    note = _Cards(archive, author_id, device_id)
    card_id = note.new_id()
    content = {
        "asset": {"remote_id": asset_id, "extension": extension},
        "backcolor": "#FFFFFFFF",
        "margins": dict.fromkeys(("left", "right", "top", "bottom"), 0),
    }
    dimensions = {"width": width, "height": height}
    gadgets = {}
    if kind in {"pdf", "thinking_tool"}:
        content.update(page_size=dimensions, page_index=page_index)
        if kind == "thinking_tool":
            content.update(usage="thinking_tool", backcolor="#FF19335E")
    else:
        content["size"] = dimensions
        if kind == "audio":
            content.update(
                in_point=0, out_point=duration, source_volume=1, is_source_muted=False
            )
            gadgets["title"] = {
                "text": "",
                "attributes": [],
                "attribute_ranges": [],
                "forecolor": "#FF000000",
                "vertical": False,
                "h_alignment": "center",
                "v_alignment": "middle",
                "font_size": 30,
                "enable_hanging_punctuation": True,
            }
    layout_scale = min(160 / width, 120 / height)
    note.data["frames"].append(
        {
            "id": card_id,
            "type": "pdf" if kind == "thinking_tool" else kind,
            "metadata": {
                "position": _position(position),
                "layout_size": {
                    "width": width * layout_scale,
                    "height": height * layout_scale,
                },
                "author": {"id": author_id, "name": author_name},
                "duration": duration,
                "unlimited_recording_time": True,
            },
            "content": content,
            "gadgets": gadgets,
        }
    )
    note.data["tree_states"].append({"id": card_id, "children": []})
    return note.pack()


class _Cards:
    def __init__(self, archive, updater, device):
        _validate_updater(updater, device)
        self.entries, self.body, self.header, self.version, _ = _read_note(archive)
        self.updater, self.device = updater, device
        self.data = self.body["data"]
        self.edges = self.data.setdefault("connections", [])
        self.nodes = {}
        self.ids = set(f["id"] for f in self.data["frames"])
        try:
            self._index(self.data["tree_states"], None)
            if self.nodes.keys() != self.ids or len(self.ids) != len(
                self.data["frames"]
            ):
                raise ValueError
            if not isinstance(self.edges, list) or any(
                edge["from"] not in self.ids or edge["to"] not in self.ids
                for edge in self.edges
            ):
                raise ValueError
        except (KeyError, TypeError, ValueError, RecursionError):
            raise ProtocolError("Invalid or unsupported card tree") from None

    def _index(self, siblings, parent):
        if not isinstance(siblings, list):
            raise ValueError
        for node in siblings:
            card_id = node["id"]
            if card_id in self.nodes:
                raise ValueError
            self.nodes[card_id] = (node, siblings, parent)
            self._index(node["children"], node)

    def node(self, card_id):
        try:
            return self.nodes[card_id]
        except KeyError:
            raise ValueError("Unknown card ID") from None

    def chain(self, *ids, reverse=False):
        link = {
            edge["to" if reverse else "from"]: edge["from" if reverse else "to"]
            for edge in self.edges
        }
        seen = set()
        for card_id in ids:
            while card_id not in seen:
                seen.add(card_id)
                if card_id not in link:
                    break
                card_id = link[card_id]
        return seen

    def require_unfolded(self, ids):
        affected = self.chain(*ids) | self.chain(*ids, reverse=True)
        if (
            self.data.get("fold_states")
            or any(
                group["top_of_group"] in affected
                for group in self.data.get("group_states", [])
            )
            or any(
                e.get("as_different_group") and (e["from"] in ids or e["to"] in ids)
                for e in self.edges
            )
        ):
            raise ValueError("This edit does not support folded or linked groups")

    def transform(self, ids, root_id, position, scale):
        root = _find_card(self.body, root_id)["metadata"]["position"]
        old = root["left"], root["top"]
        new = old if position is None else position
        for frame in self.data["frames"]:
            if frame["id"] not in ids:
                continue
            meta = frame["metadata"]
            center = meta["position"]
            meta["position"].update(
                _position(
                    (
                        new[0] + (center["left"] - old[0]) * scale,
                        new[1] + (center["top"] - old[1]) * scale,
                    )
                )
            )
            if scale != 1:
                for axis in ("width", "height"):
                    meta["layout_size"][axis] *= scale

    def new_id(self):
        card_id = str(uuid.uuid4())
        while card_id in self.ids:
            card_id = str(uuid.uuid4())
        self.ids.add(card_id)
        return card_id

    def pack(self):
        return _pack_note(
            self.entries,
            self.body,
            self.header,
            self.version,
            sorted(set(_asset_ids(self.data))),
            self.updater,
            self.device,
        )


def _subtree_ids(node):
    return {node["id"]}.union(*(_subtree_ids(child) for child in node["children"]))


def _copy_tree(node, mapping):
    return dict(
        node,
        id=mapping[node["id"]],
        children=[_copy_tree(c, mapping) for c in node["children"]],
    )
