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
pytest -q
```

## Prototype limitations

- In-memory store only (data resets after restart)
- No auth/RLS yet
- No real OCR/scraping/LLM processing yet
- No frontend yet

## Design artifacts

- `docs/` — planning and AI prompt contract docs
- `openapi/openapi.yaml` — draft API contract
- `supabase/migrations/0001_init_research_hub.sql` — initial database schema
