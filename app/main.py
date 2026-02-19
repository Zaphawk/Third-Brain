from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse
from uuid import uuid4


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
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json")
    handler.end_headers()
    if payload is not None:
        handler.wfile.write(json.dumps(payload).encode("utf-8"))


def note_to_dict(note: Note) -> dict:
    payload = asdict(note)
    payload["themes"] = [asdict(t) for t in note.themes]
    return payload


class APIServer(BaseHTTPRequestHandler):
    def _read_json(self) -> dict:
        content_len = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else "{}"
        return json.loads(raw)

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
        path = urlparse(self.path).path

        if path == "/api/notes/ingest":
            body = self._read_json()
            content_type = body.get("content_type")
            if content_type not in {"url", "pdf", "image", "text"}:
                return json_response(self, HTTPStatus.BAD_REQUEST, {"detail": "Invalid content_type"})

            raw_content = body.get("raw_content")
            if not raw_content:
                return json_response(self, HTTPStatus.BAD_REQUEST, {"detail": "raw_content is required"})

            note_id = str(uuid4())
            note = Note(
                id=note_id,
                raw_content=raw_content,
                content_type=content_type,
                source_title=body.get("source_title"),
                extracted_text=raw_content,
                summary=f"Auto-summary: {raw_content[:120]}",
                processing_status="complete",
            )
            NOTES[note_id] = note
            return json_response(self, HTTPStatus.ACCEPTED, {"id": note_id, "processing_status": note.processing_status})

        if path == "/api/notes/ingest/batch":
            body = self._read_json()
            items = body.get("items", [])
            results = []
            for item in items:
                note_id = str(uuid4())
                note = Note(
                    id=note_id,
                    raw_content=item.get("raw_content", ""),
                    content_type=item.get("content_type", "text"),
                    source_title=item.get("source_title"),
                    extracted_text=item.get("raw_content", ""),
                    summary=f"Auto-summary: {item.get('raw_content', '')[:120]}",
                    processing_status="complete",
                )
                NOTES[note_id] = note
                results.append({"id": note_id, "processing_status": "complete"})
            return json_response(self, HTTPStatus.ACCEPTED, results)

        if path.startswith("/api/notes/") and path.endswith("/confirm-themes"):
            note_id = path.split("/")[3]
            note = NOTES.get(note_id)
            if not note:
                return self._not_found()
            body = self._read_json()
            note.themes = [Theme(name=t["name"], confidence=t.get("confidence", 0.9)) for t in body.get("themes", [])]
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
