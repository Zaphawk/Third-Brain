# White Rivers Media — Research Knowledge Hub

Yes — you can run it now.

This repository includes a **runnable API prototype** (standard-library HTTP server) implementing the core ingest and note workflows.

## Run locally

```bash
python app/main.py
```

Server starts at `http://127.0.0.1:8000`.

## Endpoints implemented

- `GET /health`
- `POST /api/notes/ingest`
- `POST /api/notes/ingest/batch`
- `GET /api/notes`
- `GET /api/notes/{id}`
- `GET /api/notes/{id}/status`
- `PATCH /api/notes/{id}`
- `DELETE /api/notes/{id}`
- `POST /api/notes/{id}/confirm-themes`
- `POST /api/notes/{id}/share`
- `GET /api/search?q=...`

## Example ingest call

```bash
curl -X POST http://127.0.0.1:8000/api/notes/ingest \
  -H 'Content-Type: application/json' \
  -d '{
    "content_type":"text",
    "raw_content":"D2C growth in India is being driven by creator-led discovery.",
    "source_title":"Market Note"
  }'
```

## Test

```bash
python -m unittest discover -s tests -v
```

## Local-only safety boundary

The runnable prototype intentionally binds to `127.0.0.1`. Keep it on loopback: do not expose it through `0.0.0.0`, a reverse proxy, a tunnel, or a hosted deployment.

The target-state OpenAPI and database artifacts describe features the prototype does not yet enforce. Authentication, per-note authorization, and database row-level security policies are required before any network deployment.

## Prototype limitations

- In-memory store only (data resets after restart)
- No authentication, authorization, or RLS enforcement yet
- No real OCR/scraping/LLM processing yet
- No frontend yet

## Design artifacts

- `docs/` — planning and AI prompt contract docs
- `openapi/openapi.yaml` — draft API contract
- `supabase/migrations/0001_init_research_hub.sql` — initial database schema
