# AI Prompt Contract

## Purpose

Define stable request/response contracts for AI analysis during note ingestion.

## Model

- Primary model: Anthropic Claude Sonnet 4.5
- Optional lightweight model: Claude Haiku for non-critical enrichments

## Input Payload

```json
{
  "note_id": "uuid",
  "content_type": "url|pdf|image|text",
  "source_url": "string|null",
  "source_title": "string|null",
  "user_display_name": "string",
  "extracted_text": "string",
  "existing_themes": [
    { "id": "uuid", "name": "string", "scope": "personal|team" }
  ]
}
```

## Required Output JSON

```json
{
  "summary": "string",
  "themes": [
    {
      "name": "string",
      "confidence": 0.0,
      "is_new": false
    }
  ],
  "entities": [
    {
      "name": "string",
      "type": "person|organization|brand|market|other"
    }
  ],
  "key_quotes": ["string"]
}
```

## Rules

1. Map to existing themes when confidence > 0.70.
2. Suggest a new theme only when no existing theme crosses 0.70.
3. Return 2–4 themes.
4. Return a 2–3 sentence summary.
5. Output must be valid JSON matching the contract.

## Validation Expectations

- Reject responses that fail JSON parsing or schema validation.
- Persist raw model output for audit/debug in non-production logs.
- Re-try once with a stricter format reminder if invalid.
