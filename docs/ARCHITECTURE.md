# Bazaar AI — Architecture

## High-level flow

```text
Browser (React + TypeScript + Tailwind)
        │  REST / JSON, bearer token
        ▼
FastAPI application (app/main.py)
        │
        ├── Routers        request validation, auth/role guards, HTTP concerns
        ├── Schemas        Pydantic request/response contracts
        ├── Services       business rules, AI orchestration, file/geo helpers
        ├── Models         SQLAlchemy ORM entities
        └── Core           config, DB session, JWT + bcrypt security

                ┌──────────────────────────┐
Services ──────▶│ Configurable LLM API     │
                │ (Gemini default)         │
                └──────────┬───────────────┘
                           │ failure/disabled
                           ▼
                Deterministic catalogue-grounded fallback

Models ─────────▶ SQLite (development)
                  PostgreSQL-ready via DATABASE_URL
```

## Backend modules

| Module | Responsibility |
| --- | --- |
| `app/core/config.py` | Single settings object; all secrets from environment |
| `app/core/database.py` | Engine, sessions, declarative base, idempotent SQLite migration |
| `app/core/security.py` | bcrypt hashing, JWT encode/decode, auth and role dependencies |
| `app/models/models.py` | All domain tables and relationships |
| `app/schemas/schemas.py` | Typed API contracts for every domain |
| `app/routers/*` | One module per domain: auth, stores, products, orders, complaints, analytics, suppliers, AI, wishlist, lists, offers, delivery, categories |
| `app/services/ai_service.py` | LLM orchestration, retry, fallback, BI, recommendations, price comparison, list generation |
| `app/services/geo.py` | Haversine distance, nearby-store sorting, open-hours check |
| `app/services/lists_service.py` | Shopping-list CRUD, templates, estimation, comparison, checkout |
| `app/services/file_storage.py` | Validated image storage under `backend/uploads/` |
| `app/seed_data.py` | Idempotent local demo data |

## Request lifecycle

1. FastAPI matches a route under `/api`.
2. Pydantic validates the request body/query parameters.
3. Auth dependency resolves the bearer token to a `User`; role dependency checks access.
4. Router calls a service or performs a narrowly scoped ORM query.
5. Service uses live database rows only; AI matches are constrained to real catalogues.
6. Response is serialized through a Pydantic schema.

## AI design principles

- Provider/model/key are configuration, never source constants.
- LLM output is used only for interpretation; product ids, prices, stock and store
  details are always re-read from the database.
- Retry with bounded exponential backoff; deterministic fallback on failure.
- No invented products, prices, stores, orders or resolutions.
- Image payloads are size-limited and validated before being sent to a provider.

## Reliability decisions

- Startup creates all tables, applies missing-column migration and seeds idempotently.
- Order placement validates store approval, fulfilment mode, stock and minimum amount.
- Stock is decremented inside the order transaction; cancellations restock.
- Complaint status transitions are validated server-side.
- Uploads reject unsupported MIME types, oversized payloads and non-image bytes.
- Delivery updates are explicit and role-scoped; no simulated progress is written.

## Frontend architecture

- Vite + React 18 + TypeScript strict mode.
- Tailwind CSS for styling; `lucide-react` for icons.
- `src/lib/api.ts` centralises base URL, headers, token injection and error parsing.
- `src/App.tsx` is the Stage 1 shell; feature pages are planned, not faked.
- Dev proxy forwards `/api` to FastAPI; production can use `VITE_API_BASE_URL`.

## Separation from Listo AI

The new project lives only in `Bazaar_AI`. The old archive was extracted to a
temporary inspection directory and left untouched. No old source, `.env`, DB or
build output was copied into this project.
