# Implementation Plan — Research Knowledge Hub

## Delivery Principles

- Start with the AI pipeline and data model (core product value)
- Keep intake flow frictionless (drop/paste/confirm)
- Ensure every AI suggestion is user-editable
- Build with observability from day one (state transitions + status)

## Phase 0: Foundation (Week 1)

- Finalize architecture decisions:
  - Backend runtime (FastAPI vs Fastify)
  - Queue engine (Inngest vs BullMQ)
  - Embeddings provider (OpenAI vs Voyage)
- Create monorepo scaffold
- Configure Supabase project and baseline environments
- Set up linting, formatting, CI checks

## Phase 1: Data + Ingest Pipeline (Weeks 2–3)

- Deploy schema migration (`notes`, `themes`, `note_themes`, `note_relations`, `users`)
- Build `POST /api/notes/ingest` and batch ingest endpoint
- Implement extraction adapters:
  - URL readability extraction
  - PDF parsing
  - Image OCR
  - plain text passthrough
- Implement note state machine:
  - `created -> extracting -> analyzing -> review -> confirmed -> shared`

## Phase 2: AI Enrichment (Weeks 3–4)

- Implement structured Claude analysis call
- Add embedding generation and persistence
- Add relation discovery via pgvector nearest neighbors
- Add retry/backoff and dead-letter workflow

## Phase 3: Core UX (Weeks 4–6)

- Intake view with drag/drop and paste support
- Real-time processing queue status
- Review panel:
  - editable summary
  - editable themes
  - related notes list
- Knowledge base list + filters + search bar

## Phase 4: Search + Team Layer (Weeks 6–7)

- Hybrid search endpoint and ranking
- Team notes browsing endpoints and UI
- Theme management (rename/merge)
- Share/unshare note flow

## Phase 5: Stabilization (Week 8)

- Performance tuning (search latency, ingest timing)
- Security hardening (RLS, authz checks)
- Error states and resilience validation
- UAT with pilot users

## Definition of Done (MVP)

- Ingest supports URL/PDF/image/text within specified latency targets
- AI summary + themes displayed for every processed note
- User can confirm/edit themes in one pass
- Keyword and semantic retrieval both functional
- Team sharing and team browsing operational
