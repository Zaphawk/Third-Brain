from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse
from uuid import uuid4


ALLOWED_CONTENT_TYPES = frozenset({"url", "pdf", "image", "text"})
MAX_JSON_BODY_BYTES = 1_048_576
MAX_BATCH_ITEMS = 100


class ClientInputError(ValueError):
    def __init__(self, detail: str, status: HTTPStatus = HTTPStatus.BAD_REQUEST) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status = status


@dataclass
class Theme:
    name: str
    confidence: float = 0.9


@dataclass
class Note:
    id: str
    raw_content: str
    content_type: str
    source_title: Optional[str] = None
    summary: str = ""
    extracted_text: str = ""
    is_shared: bool = False
    processing_status: str = "complete"
    themes: List[Theme] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


NOTES: Dict[str, Note] = {}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def json_response(handler: BaseHTTPRequestHandler, status: int, payload: dict | list | None = None) -> None:
    body = b"" if payload is None else json.dumps(payload).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    if body:
        handler.wfile.write(body)


def note_to_dict(note: Note) -> dict:
    payload = asdict(note)
    payload["themes"] = [asdict(t) for t in note.themes]
    return payload


def validate_ingest_item(item: object, field: str = "body") -> dict:
    if not isinstance(item, dict):
        raise ClientInputError(f"{field} must be an object")

    content_type = item.get("content_type")
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise ClientInputError(f"{field}.content_type is invalid")

    raw_content = item.get("raw_content")
    if not isinstance(raw_content, str) or not raw_content.strip():
        raise ClientInputError(f"{field}.raw_content is required")

    source_title = item.get("source_title")
    if source_title is not None and not isinstance(source_title, str):
        raise ClientInputError(f"{field}.source_title must be a string or null")

    return {
        "content_type": content_type,
        "raw_content": raw_content,
        "source_title": source_title,
    }


def validate_batch(body: dict) -> List[dict]:
    items = body.get("items")
    if not isinstance(items, list):
        raise ClientInputError("body.items must be an array")
    if not items:
        raise ClientInputError("body.items must contain at least one item")
    if len(items) > MAX_BATCH_ITEMS:
        raise ClientInputError(
            f"body.items cannot contain more than {MAX_BATCH_ITEMS} items",
            HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
        )
    return [validate_ingest_item(item, f"body.items[{index}]") for index, item in enumerate(items)]


def validate_themes(body: dict) -> List[Theme]:
    items = body.get("themes")
    if not isinstance(items, list):
        raise ClientInputError("body.themes must be an array")

    themes = []
    for index, item in enumerate(items):
        field = f"body.themes[{index}]"
        if not isinstance(item, dict):
            raise ClientInputError(f"{field} must be an object")

        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ClientInputError(f"{field}.name is required")

        confidence = item.get("confidence", 0.9)
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) or not 0 <= confidence <= 1:
            raise ClientInputError(f"{field}.confidence must be a number between 0 and 1")

        themes.append(Theme(name=name.strip(), confidence=float(confidence)))

    return themes


def create_note(item: dict) -> Note:
    raw_content = item["raw_content"]
    note = Note(
        id=str(uuid4()),
        raw_content=raw_content,
        content_type=item["content_type"],
        source_title=item["source_title"],
        extracted_text=raw_content,
        summary=f"Auto-summary: {raw_content[:120]}",
        processing_status="complete",
    )
    NOTES[note.id] = note
    return note


class APIServer(BaseHTTPRequestHandler):
    def _read_json(self) -> dict:
        raw_content_len = self.headers.get("Content-Length", "0")
        try:
            content_len = int(raw_content_len)
        except ValueError as exc:
            raise ClientInputError("Content-Length must be an integer") from exc

        if content_len < 0:
            raise ClientInputError("Content-Length cannot be negative")
        if content_len > MAX_JSON_BODY_BYTES:
            raise ClientInputError(
                f"JSON body cannot exceed {MAX_JSON_BODY_BYTES} bytes",
                HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            )

        raw = self.rfile.read(content_len) if content_len > 0 else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ClientInputError("Malformed JSON body") from exc

        if not isinstance(payload, dict):
            raise ClientInputError("JSON body must be an object")
        return payload

    def _client_error(self, error: ClientInputError) -> None:
        json_response(self, error.status, {"detail": error.detail})

    def _not_found(self) -> None:
        json_response(self, HTTPStatus.NOT_FOUND, {"detail": "Not found"})

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/health":
            return json_response(self, HTTPStatus.OK, {"ok": True})

        if path == "/api/notes":
            query = parse_qs(parsed.query)
            is_shared = query.get("is_shared", [None])[0]
            notes = list(NOTES.values())
            if is_shared is not None:
                shared = is_shared.lower() == "true"
                notes = [n for n in notes if n.is_shared == shared]
            return json_response(self, HTTPStatus.OK, [note_to_dict(n) for n in notes])

        if path == "/api/search":
            q = parse_qs(parsed.query).get("q", [""])[0].lower()
            results = [
                n
                for n in NOTES.values()
                if q in n.raw_content.lower() or q in n.summary.lower() or (n.source_title and q in n.source_title.lower())
            ]
            return json_response(self, HTTPStatus.OK, [note_to_dict(n) for n in results])

        if path.startswith("/api/notes/") and path.endswith("/status"):
            note_id = path.split("/")[3]
            note = NOTES.get(note_id)
            if not note:
                return self._not_found()
            return json_response(self, HTTPStatus.OK, {"id": note.id, "processing_status": note.processing_status})

        if path.startswith("/api/notes/"):
            note_id = path.split("/")[3]
            note = NOTES.get(note_id)
            if not note:
                return self._not_found()
            return json_response(self, HTTPStatus.OK, note_to_dict(note))

        return self._not_found()

    def do_POST(self) -> None:  # noqa: N802
        try:
            self._handle_post()
        except ClientInputError as error:
            self._client_error(error)

    def _handle_post(self) -> None:
        path = urlparse(self.path).path

        if path == "/api/notes/ingest":
            item = validate_ingest_item(self._read_json())
            note = create_note(item)
            return json_response(
                self,
                HTTPStatus.ACCEPTED,
                {"id": note.id, "processing_status": note.processing_status},
            )

        if path == "/api/notes/ingest/batch":
            items = validate_batch(self._read_json())
            notes = [create_note(item) for item in items]
            results = []
            for note in notes:
                results.append({"id": note.id, "processing_status": note.processing_status})
            return json_response(self, HTTPStatus.ACCEPTED, results)

        if path.startswith("/api/notes/") and path.endswith("/confirm-themes"):
            note_id = path.split("/")[3]
            note = NOTES.get(note_id)
            if not note:
                return self._not_found()
            note.themes = validate_themes(self._read_json())
            note.updated_at = now_iso()
            return json_response(self, HTTPStatus.OK, note_to_dict(note))

        if path.startswith("/api/notes/") and path.endswith("/share"):
            note_id = path.split("/")[3]
            note = NOTES.get(note_id)
            if not note:
                return self._not_found()
            note.is_shared = True
            note.updated_at = now_iso()
            return json_response(self, HTTPStatus.OK, note_to_dict(note))

        return self._not_found()

    def do_PATCH(self) -> None:  # noqa: N802
        try:
            self._handle_patch()
        except ClientInputError as error:
            self._client_error(error)

    def _handle_patch(self) -> None:
        path = urlparse(self.path).path
        if path.startswith("/api/notes/"):
            note_id = path.split("/")[3]
            note = NOTES.get(note_id)
            if not note:
                return self._not_found()
            body = self._read_json()
            if "summary" in body:
                note.summary = body["summary"]
            if "is_shared" in body:
                note.is_shared = bool(body["is_shared"])
            note.updated_at = now_iso()
            return json_response(self, HTTPStatus.OK, note_to_dict(note))
        return self._not_found()

    def do_DELETE(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path.startswith("/api/notes/"):
            note_id = path.split("/")[3]
            if note_id not in NOTES:
                return self._not_found()
            del NOTES[note_id]
            return json_response(self, HTTPStatus.NO_CONTENT)
        return self._not_found()


def run(host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), APIServer)
    print(f"Server running on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    run()
