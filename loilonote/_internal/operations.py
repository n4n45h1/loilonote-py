from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Callable, Generic, Mapping, TypeVar, overload
from urllib.parse import quote

from ..models import Identifier, Upload
from .models import (
    CourseGroupPayload,
    MaterialFolderPayload,
    NotePagePayload,
    SharedNotePagePayload,
    SubmissionPagePayload,
    TimelinePagePayload,
)

if TYPE_CHECKING:
    from .client import APIClient

T = TypeVar("T")
_FIELDS = re.compile(r"{(\w+)}")


def _field_name(value: str) -> str:
    return value.lstrip("!~@")


def _path_part(value: Identifier) -> str:
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise TypeError("Path IDs must be strings or integers")
    raw = str(value)
    if raw in {"", ".", ".."} or any(x in raw for x in ("/", "\\", "%")):
        raise ValueError("Invalid path ID")
    return quote(raw, safe="")


@dataclass(frozen=True)
class Operation(Generic[T]):
    method: str
    route: str
    query: str = ""
    body: str = ""
    encoding: str = ""
    response: str = "json"
    defaults: Mapping[str, Any] = field(default_factory=dict)
    body_defaults: Mapping[str, Any] = field(default_factory=dict)
    service: str = "core"
    verified: bool = False
    name: str = field(default="", init=False)

    def __set_name__(self, owner: type, name: str) -> None:
        object.__setattr__(self, "name", name)

    @overload
    def __get__(self, client: None, owner: type | None = None) -> Operation[T]: ...

    @overload
    def __get__(
        self, client: APIClient, owner: type | None = None
    ) -> Callable[..., T]: ...

    def __get__(self, client: APIClient | None, owner: type | None = None):
        if client is None:
            return self
        labels = _FIELDS.findall(self.route)
        body_fields = self.body.split()
        query_fields = self.query.split()
        usage = [*labels, *(_field_name(f) for f in query_fields + body_fields)]

        def call(*parts: Identifier, **fields: Any) -> T:
            if len(parts) > len(labels):
                raise TypeError(f"Path arguments: {', '.join(labels)}")
            path: dict[str, str] = {}
            for index, name in enumerate(labels):
                if index < len(parts):
                    if name in fields:
                        raise TypeError(f"Duplicate path argument: {name}")
                    value = parts[index]
                elif name in fields:
                    value = fields.pop(name)
                else:
                    raise TypeError(f"Missing path argument: {name}")
                if name == "layer" and value not in (
                    "annotation_layers",
                    "extension_layers",
                ):
                    raise ValueError(
                        "layer must be annotation_layers or extension_layers"
                    )
                path[name] = _path_part(value)
            parameters = dict(self.defaults)
            payload: Any = dict(self.body_defaults)
            if self.name == "rename_note":
                payload["id"] = path["note_id"]
            if self.name == "get_courses_attributes" and isinstance(
                fields.get("ids"), (list, tuple)
            ):
                fields["ids"] = json.dumps(fields["ids"], separators=(",", ":"))

            def assign(
                specs: list[str], target: dict[str, Any], *, stringify: bool = False
            ) -> None:
                for spec in specs:
                    key = _field_name(spec)
                    if key not in fields:
                        if spec.startswith("!") and key not in target:
                            raise TypeError(f"Missing required field: {key}")
                        continue
                    value = fields.pop(key)
                    if value is None and not spec.startswith("!"):
                        target.pop(key, None)
                        continue
                    if value is None:
                        raise TypeError(f"Required field must not be None: {key}")
                    if "@" in spec and not isinstance(value, (Upload, bytes)):
                        raise TypeError(f"{key} must be Upload or bytes")
                    if "~" in spec and not (key == "send_to" and value == "all"):
                        value = json.dumps(
                            value, ensure_ascii=False, separators=(",", ":")
                        )
                    elif stringify and isinstance(value, bool):
                        value = (
                            ("1" if value else "0")
                            if key == "state"
                            else ("true" if value else "false")
                        )
                    target[key] = value

            assign(query_fields, parameters, stringify=True)
            if self.encoding == "raw":
                payload = fields.pop("content", None)
                if not isinstance(payload, bytes):
                    raise TypeError("content must be bytes")
            elif self.body == "*":
                data = fields.pop("payload", None)
                if not isinstance(data, Mapping):
                    raise TypeError("payload must be a mapping")
                payload = dict(data)
            else:
                assign(
                    body_fields,
                    payload,
                    stringify=self.encoding in {"form", "multipart"},
                )
                if (
                    self.route in ("/api/notes/upload", "/api/notes/import")
                    and payload.get("course_id") == "self-study"
                ):
                    payload.pop("course_id")
                if payload.get("destination_course_id") == "self-study":
                    payload["destination_course_id"] = "0"
            content_type = (
                fields.pop("content_type", None) if self.encoding == "raw" else None
            )
            if fields:
                raise TypeError(f"Unexpected argument: {next(iter(fields))}")
            return client._execute(
                self, self.route.format(**path), parameters, payload, content_type
            )

        call.__name__ = self.name
        evidence = (
            "Live read verified for one account."
            if self.verified
            else "Not live verified."
        )
        fields = (
            ["content", "content_type"]
            if self.encoding == "raw"
            else ["payload"]
            if self.body == "*"
            else []
        )
        call.__doc__ = f"{self.method} {self.route}. {evidence} Arguments: {', '.join(usage + fields)}."
        return call


def op(method: str, path: str, **options: Any) -> Operation[Any]:
    return Operation(method, "/api" + path, **options)


class Operations:
    """Public endpoint methods and their on-wire field names."""

    list_courses: Operation[list[CourseGroupPayload]] = op(
        "GET", "/courses/v3", query="all", verified=True
    )
    list_closed_years = op("GET", "/courses/ended", verified=True)
    list_closed_courses = op("GET", "/courses/ended/{year}/v2", query="all")
    get_course = op(
        "GET", "/courses/{course_id}", query="has_graduated_student", verified=True
    )
    get_courses_attributes = op(
        "GET", "/courses/attributes", query="!ids", verified=True
    )
    get_course_user_status = op("GET", "/courses/{course_id}/user_status")
    get_course_teacher_status = op("GET", "/courses/{course_id}/teacher_status")
    get_course_temporary_teachers = op("GET", "/courses/{course_id}/temporary_teachers")
    list_subject_courses = op("GET", "/subjects/{subject_id}/courses/v2")
    get_user = op("GET", "/users/{user_id}")
    list_user_groups = op("GET", "/user_groups")
    get_user_group = op("GET", "/user_groups/{group_id}")
    get_user_group_code = op("GET", "/user_groups/{group_id}/code", response="key:code")
    get_user_group_by_code = op("GET", "/user_groups/by_code/{code}")
    link_course = op(
        "POST", "/courses", body="!subject_id !user_group_id", encoding="form"
    )
    create_course = op(
        "POST", "/courses", body="!subject_name !user_group_id", encoding="form"
    )
    attend_course = op("POST", "/courses/{course_id}/attend")
    leave_course = op("POST", "/courses/0/attend")
    delete_course = op("DELETE", "/courses/{course_id}")
    create_user_group = op("POST", "/user_groups", body="!name", encoding="form")
    join_user_group = op(
        "POST", "/user_groups/{group_id}/join/v2", body="!code", encoding="form"
    )
    delete_user_group = op("DELETE", "/user_groups/{group_id}")
    join_subject = op("POST", "/subjects/{subject_id}/join")
    leave_subject = op("POST", "/subjects/{subject_id}/leave")

    list_notes: Operation[NotePagePayload] = op(
        "GET",
        "/notes/v2",
        query="!course_id next_page_key limit order_by",
        defaults={"order_by": "update_time_asc"},
        verified=True,
    )
    list_shared_notes: Operation[SharedNotePagePayload] = op(
        "GET",
        "/notes/shared/v3",
        query="!course_id next_page_key limit order_by",
        defaults={"order_by": "update_time_asc"},
        verified=True,
    )
    get_course_note = op("GET", "/courses/{course_id}/notes/{note_id}")
    get_note_info = op("GET", "/notes/{note_id}/info")
    download_note: Operation[bytes] = op("GET", "/notes/{note_id}", response="bytes")
    get_note_headers = op(
        "HEAD", "/notes/{note_id}", response="note_headers", verified=True
    )
    get_note_group = op("GET", "/note_groups/{group_id}")
    list_note_group_notes = op(
        "GET", "/note_groups/{group_id}/notes", query="next_page_key limit order_by"
    )
    list_trashed_notes = op("GET", "/notes/trash", query="!course_id next_page_key")
    list_trashed_shared_notes = op(
        "GET", "/notes/trash/shared/v2", query="!course_id next_page_key"
    )
    list_note_members = op("GET", "/notes/{note_id}/members")
    get_share_work_config = op("GET", "/lns_share_work")
    download_note_snapshot = op(
        "GET",
        "/notes/{note_id}/snapshot",
        query="!protocol_version",
        response="download:loilo_note_revision",
    )
    download_note_snapshot_by_id = op(
        "GET", "/notes/{note_id}/snapshots/{snapshot_id}", response="bytes"
    )
    list_note_snapshot_history = op(
        "GET",
        "/notes/{note_id}/snapshot_history",
        query="next_page_key limit sampling_period order_by before_updated_at since_updated_at",
    )
    list_note_command_logs = op(
        "GET",
        "/notes/{note_id}/cmd_logs",
        query="card_id limit before after ~usernames next_page_key language include_all",
    )
    download_note_command_logs = op(
        "GET",
        "/notes/{note_id}/cmd_logs/download",
        response="download",
        query="card_id limit before after ~usernames next_page_key language include_all output_timezone",
    )
    get_note_thumbnail = op(
        "GET", "/notes/{note_id}/thumbnails/{level}", response="bytes"
    )
    get_shared_note_thumbnail = op(
        "GET", "/notes/{note_id}/snapshot/thumbnails/{level}", response="bytes"
    )
    create_note = op(
        "POST",
        "/notes/upload",
        body="!name course_id !version !@data",
        encoding="multipart",
    )
    upload_note = op(
        "POST",
        "/notes/upload",
        body="!id course_id !version !@data !~assets",
        encoding="multipart",
    )
    import_note = op(
        "POST", "/notes/import", body="course_id !@file", encoding="multipart"
    )
    copy_notes = op(
        "POST",
        "/notes/multi_copy",
        body="!~note_ids !destination_course_id name_suffix",
        encoding="multipart",
    )
    restore_notes = op("POST", "/notes/restore", body="!~note_ids", encoding="form")
    restore_shared_notes = op(
        "POST", "/notes/restore/shared", body="!~note_ids", encoding="form"
    )
    rename_note = op(
        "POST", "/notes/{note_id}/rename", body="!name", encoding="multipart"
    )
    export_note = op(
        "POST",
        "/notes/{note_id}/export",
        body="!~assets",
        encoding="form",
        response="bytes",
    )
    make_note_shared = op(
        "POST",
        "/notes/{note_id}/make_shared",
        body="!protocol_version !teacher_permission !student_permission note_group_id ~members",
        encoding="json",
    )
    create_shared_notes_per_student = op(
        "POST",
        "/notes/shared/per_student",
        encoding="multipart",
        body="!protocol_version !course_id !note_group_name !teacher_permission !student_permission !@data ~thumbnails",
    )
    update_note_info = op(
        "PATCH",
        "/notes/{note_id}/info",
        body="student_permission teacher_permission",
        encoding="json",
    )
    delete_note = op("DELETE", "/notes/{note_id}")
    add_note_permissions = op(
        "POST", "/notes/{note_id}/members", body="!~permissions", encoding="json"
    )
    remove_note_permissions = op(
        "POST", "/notes/{note_id}/members/delete/v2", body="!~user_ids", encoding="json"
    )
    update_note_permissions = op(
        "PATCH", "/notes/{note_id}/members", body="!~permissions", encoding="json"
    )
    leave_note = op("POST", "/notes/{note_id}/members/leave")
    create_note_snapshot = op(
        "POST",
        "/notes/{note_id}/snapshot",
        body="!protocol_version !revision !@file",
        encoding="multipart",
    )
    delete_note_snapshot_history = op(
        "POST",
        "/notes/{note_id}/snapshot_history/delete",
        body="before_id after_id",
        encoding="json",
    )
    upload_note_thumbnails = op(
        "POST",
        "/notes/{note_id}/thumbnails",
        body="!version !~thumbnails",
        encoding="multipart",
    )
    upload_shared_note_thumbnails = op(
        "POST",
        "/notes/{note_id}/snapshot/thumbnails",
        body="!revision !~thumbnails",
        encoding="multipart",
    )
    set_shared_note_unlocked = op(
        "POST",
        "/courses/{course_id}/shared_note_unlocked",
        body="!unlocked duration shared_note_unlock_finish_at",
        encoding="json",
    )
    create_note_group = op(
        "POST",
        "/note_groups",
        body="!note_group_name !course_id !is_shared",
        encoding="json",
    )
    rename_note_group = op(
        "POST", "/note_groups/{group_id}/rename", body="!name", encoding="form"
    )
    restore_note_group = op("POST", "/note_groups/{group_id}/restore")
    update_group_note_permissions = op(
        "POST",
        "/note_groups/{group_id}/notes_permission",
        body="!student_permission",
        encoding="json",
    )
    delete_note_group = op("DELETE", "/note_groups/{group_id}")
    move_note_to_group = op(
        "PUT", "/notes/{note_id}/note_group", body="!note_group_id", encoding="json"
    )
    move_note_out_of_group = op("DELETE", "/notes/{note_id}/note_group")

    list_shared_material_subjects = op(
        "GET",
        "/courses/{course_id}/document_group_shared_subjects",
        query="next_page_key",
        verified=True,
    )
    get_material_folder: Operation[MaterialFolderPayload] = op(
        "GET",
        "/document_groups/{group_id}/contents",
        verified=True,
    )
    get_material_folder_path = op("GET", "/document_groups/{group_id}/path_info")
    get_document_path = op("GET", "/documents/{document_id}/path_info")
    list_trashed_material_folders = op(
        "GET",
        "/document_groups/trash",
        query="!root_group_id limit next_page_key",
        defaults={"limit": 100},
    )
    list_trashed_documents = op(
        "GET",
        "/documents/trash",
        query="!root_group_id limit next_page_key",
        defaults={"limit": 100},
    )
    download_document: Operation[bytes] = op(
        "GET", "/documents/{document_id}", response="bytes"
    )
    download_document_latest_edit = op(
        "GET",
        "/documents/{document_id}/latest_edit_snapshot",
        query="!protocol_version",
        response="download:loilo_document_revision",
    )
    get_document_layer = op(
        "GET", "/documents/{document_id}/{layer}/{index}", query="!after_generation"
    )
    get_document_layer_snapshot = op(
        "GET", "/documents/{document_id}/{layer}/snapshots/{snapshot_id}"
    )
    get_document_layer_snapshot_page = op(
        "GET", "/documents/{document_id}/{layer}/snapshots/{snapshot_id}/{index}"
    )
    download_asset: Operation[bytes] = op("GET", "/assets/{asset_id}", response="bytes")
    get_asset_info = op("GET", "/assets/{asset_id}/info")
    get_asset_metadata = op("GET", "/assets/{asset_id}/metadata")
    get_asset_page_metadata = op("GET", "/assets/{asset_id}/metadata/{index}")
    get_asset_thumbnail = op(
        "GET", "/assets/{asset_id}/thumbnail/{index}/{size}", response="bytes"
    )
    get_document_thumbnail = op(
        "GET", "/documents/{document_id}/thumbnail/{index}/{size}", response="bytes"
    )
    get_document_snapshot_thumbnail = op(
        "GET",
        "/documents/{document_id}/snapshots/{snapshot_id}/thumbnail/{index}/{size}",
        response="bytes",
    )
    get_document_annotation_thumbnail = op(
        "GET",
        "/documents/{document_id}/annotation_layers/thumbnail/{index}/{size}",
        response="bytes",
    )
    get_document_annotation_snapshot_thumbnail = op(
        "GET",
        "/documents/{document_id}/annotation_layers/snapshots/{snapshot_id}/thumbnail/{index}/{size}",
        response="bytes",
    )
    create_material_folder = op(
        "POST",
        "/document_groups/{group_id}/new_subfolder",
        body="!name",
        encoding="form",
    )
    rename_material_folder = op(
        "POST", "/document_groups/{group_id}/rename", body="!name", encoding="form"
    )
    rename_document = op(
        "POST", "/documents/{document_id}/rename", body="!name", encoding="form"
    )
    restore_material_folder = op(
        "POST",
        "/document_groups/{group_id}/restore",
        body="!restore_to",
        encoding="form",
    )
    restore_document = op(
        "POST", "/documents/{document_id}/restore", body="!restore_to", encoding="form"
    )
    copy_material_folders = op(
        "POST",
        "/document_groups/copy",
        body="!~document_group_ids !destination",
        encoding="form",
    )
    copy_documents = op(
        "POST", "/documents/copy", body="!~document_ids !destination", encoding="form"
    )
    move_material_folders = op(
        "POST",
        "/document_groups/move",
        body="!~document_group_ids !destination",
        encoding="form",
    )
    move_documents = op(
        "POST", "/documents/move", body="!~document_ids !destination", encoding="form"
    )
    delete_material_folders = op(
        "POST", "/document_groups/delete", body="!~document_group_ids", encoding="form"
    )
    delete_documents = op(
        "POST", "/documents/delete", body="!~document_ids", encoding="form"
    )
    import_document = op(
        "POST", "/documents/import", body="!group_id !@file", encoding="multipart"
    )
    export_document = op(
        "POST",
        "/documents/{document_id}/export",
        body="~assets",
        encoding="form",
        response="bytes",
    )
    upload_material_document = op(
        "POST",
        "/documents/as_material/v2",
        body="!group_id !name !generic_file_id !~assets !~thumbnails ~annotation_thumbnails",
        encoding="multipart",
    )
    add_asset_to_material_box = op(
        "POST", "/documents/assets", body="!group_id !asset !name", encoding="form"
    )
    update_document_layer = op(
        "PATCH",
        "/documents/{document_id}/{layer}/{index}",
        body="version ignore_base garbage contents canvas",
        encoding="json",
    )
    create_document_edit_snapshot = op(
        "POST",
        "/documents/{document_id}/edit_snapshots",
        body="!protocol_version !revision !@file ~outdated_thumbnails",
        encoding="multipart",
    )
    upload_document_thumbnail = op(
        "POST",
        "/documents/{document_id}/thumbnail/{index}",
        body="revision generation !@data",
        encoding="multipart",
    )
    upload_document_annotation_thumbnail = op(
        "POST",
        "/documents/{document_id}/annotation_layers/thumbnail/{index}",
        body="generation !@data",
        encoding="multipart",
    )
    upload_generic_file = op(
        "POST", "/generic_files", query="!extension", encoding="raw"
    )
    create_asset = op(
        "POST",
        "/assets",
        body="!generic_file_id !page_count !~metadata !~thumbnails",
        encoding="json",
        response="key:result",
    )
    update_asset_metadata = op(
        "PUT",
        "/assets/{asset_id}/metadata_and_thumbnails",
        body="!~metadata !~thumbnails",
        encoding="json",
    )

    list_timeline: Operation[TimelinePagePayload] = op(
        "GET",
        "/courses/{course_id}/timeline_entries",
        query="count before after omit_submission_related",
        defaults={"omit_submission_related": "true"},
        verified=True,
    )
    get_timeline_unread_count = op(
        "GET",
        "/courses/{course_id}/timeline_entries/unread_count",
        response="key:count",
    )
    list_send_reservations = op(
        "GET", "/share_reservations", query="course_id next_page_key limit order_by"
    )
    send_document = op(
        "POST",
        "/courses/{course_id}/share/v2",
        body="!@data !~send_to send_at !~thumbnails !~annotation_thumbnails",
        encoding="multipart",
    )
    reply_to_document_v2 = op(
        "POST",
        "/documents/{document_id}/reply/v2",
        body="~thumbnails ~annotation_thumbnails ~with_remark",
        body_defaults={"with_remark": "false"},
        encoding="multipart",
        response="reply_v2",
    )
    reply_to_document = op(
        "POST",
        "/documents/{document_id}/reply/v3",
        body="!revision !@data ~thumbnails",
        encoding="multipart",
    )
    update_send_reservation = op(
        "PATCH",
        "/share_reservations/{reservation_id}",
        body="!~send_to !send_at",
        encoding="json",
    )
    delete_send_reservation = op("DELETE", "/share_reservations/{reservation_id}")
    delete_timeline_entry = op(
        "DELETE", "/courses/{course_id}/timeline_entries/{entry_id}"
    )
    list_submissions: Operation[SubmissionPagePayload] = op(
        "GET",
        "/courses/{course_id}/submissions/v2",
        query="next_page_key limit",
        verified=True,
    )
    get_submission_info = op(
        "GET",
        "/courses/{course_id}/submissions/{submission_number}/info",
        defaults={"has_open_at_capability": "true"},
    )
    is_submitted = op(
        "GET",
        "/courses/{course_id}/submissions/{submission_number}/submitted",
        response="key:result",
    )
    list_submission_answers = op(
        "GET",
        "/courses/{course_id}/submissions/{submission_number}/documents/v3",
        query="next_page_key limit",
        defaults={"show_snapshot": "true"},
    )
    list_active_submission_messages = op(
        "GET", "/submission_messages/active", query="!~course_ids"
    )
    list_submission_history = op(
        "GET",
        "/courses/{course_id}/submissions/{submission_number}/authors/{author_id}/history",
        query="limit before_generation",
        defaults={"show_snapshot": "true"},
    )
    get_submission_history_attributes = op(
        "GET",
        "/courses/{course_id}/submissions/{submission_number}/authors/{author_id}/history/attributes",
    )
    submit_document = op(
        "POST",
        "/courses/{course_id}/submissions/{submission_number}/v2",
        body="!@data !~thumbnails !~annotation_thumbnails",
        encoding="multipart",
    )
    create_submission = op(
        "POST",
        "/courses/{course_id}/submissions",
        encoding="form",
        body="submission_message expiry hide_author reveal_answer preparation real_time_feedback document_edit_method open_at",
    )
    update_submission = op(
        "PATCH",
        "/courses/{course_id}/submissions/{submission_id}",
        encoding="form",
        body="submission_message expiry hide_author reveal_answer preparation real_time_feedback document_edit_method open_at",
    )
    delete_submission = op("DELETE", "/courses/{course_id}/submissions/{submission_id}")

    get_screen_sharing_state = op(
        "GET", "/courses/{course_id}/screen_sharing", response="optional_json"
    )
    get_screen_sharing_readiness = op(
        "GET", "/courses/{course_id}/screen_sharing/{session_id}/ready"
    )
    lock_screen = op("POST", "/courses/{course_id}/lock_screen", query="duration")
    unlock_screen = op("POST", "/courses/{course_id}/unlock_screen")
    set_tunnel_enabled = op(
        "POST",
        "/courses/{course_id}/tunnel_enabled",
        body="!enabled duration autolock_tunnel_at",
        encoding="json",
    )
    start_screen_sharing = op(
        "POST",
        "/courses/{course_id}/screen_sharing",
        body="*",
        encoding="json",
        defaults={"has_lns_share_capability": "true"},
    )
    upload_screen_sharing_document = op(
        "POST",
        "/courses/{course_id}/screen_sharing/documents",
        body="!~assets !page_count !@data",
        encoding="multipart",
    )
    update_screen_sharing = op(
        "PATCH",
        "/courses/{course_id}/screen_sharing/{session_id}",
        body="*",
        encoding="json",
        defaults={"has_lns_share_capability": "true"},
    )
    set_screen_sharing_ready = op(
        "POST",
        "/courses/{course_id}/screen_sharing/{session_id}/ready",
        body="!state",
        encoding="form",
    )
    keep_screen_sharing_alive = op(
        "POST",
        "/courses/{course_id}/screen_sharing/{session_id}/keepalive",
        body="!expiration",
        encoding="form",
    )
    stop_screen_sharing = op(
        "DELETE", "/courses/{course_id}/screen_sharing/{session_id}"
    )
    list_mobile_pushes = op("GET", "/mobile_push", query="course_id")
    mark_mobile_pushes_read = op("DELETE", "/mobile_push/selected", query="!~selection")
    register_mobile_push = op(
        "POST",
        "/mobile_push/device",
        body="!token !platform !~attributes !lang !timezone",
        encoding="form",
    )
    notify_background = op("GET", "/status/enter_background")
    change_password = op(
        "POST",
        "/users/password",
        body="!old_password !new_password !new_password_confirmation !language",
        encoding="json",
    )
    web_update_password = op(
        "POST", "/password", body="*", encoding="json", service="web"
    )
    web_set_push_token = op(
        "POST", "/push-token", body="!token", encoding="json", service="web"
    )
    get_ogp_metadata = op(
        "POST", "/ogp", body="!url", encoding="json", service="web", response="key:page"
    )

    get_quiz_cover = op("GET", "/quiz/{quiz_id}/cover", service="loilonote-quiz")
    create_quiz = op(
        "POST", "/quiz", service="loilonote-quiz", body="!preset", encoding="json"
    )
    merge_quizzes = op(
        "POST",
        "/quiz/merge",
        service="loilonote-quiz",
        body="!quizIds !preset",
        encoding="json",
    )
    fork_quiz = op(
        "POST", "/quiz/{quiz_id}/fork", service="loilonote-quiz", response="key:quizId"
    )
    get_attendance_cover = op(
        "GET", "/attendance/{attendance_id}/cover", service="loilonote-attendance"
    )
    create_attendance = op("POST", "/attendance/new", service="loilonote-attendance")
    fork_attendance = op(
        "POST",
        "/attendance/{attendance_id}/fork",
        service="loilonote-attendance",
        response="key:attendanceId",
    )
    list_share_note_commands = op(
        "GET",
        "/shared-notes/{note_id}/commands",
        service="loilonote-share",
        query="start end count",
        defaults={"hasNoopCapability": "true", "start": "-", "end": "+"},
        response="key:commands",
    )
    list_share_document_commands = op(
        "GET",
        "/documents/{document_id}/commands",
        service="loilonote-share",
        query="start end count",
        defaults={"start": "-", "end": "+"},
        response="key:commands",
    )
