# BAZAAR AI

**AI-Powered Multi-Store Commerce and Business Management Platform**

> One Marketplace. Every Local Business.

BAZAAR AI is a separate project under `D:\College\BazaarAI\Bazaar_AI`. The earlier
Listo AI project was only inspected; its files, secrets and image mappings were
never copied, modified or deleted.

## Status: Stage 7 complete

All seven stages are complete: foundation, backend/database, full frontend,
AI assistant + verified local image library, Stage 5 integration/QA/hardening,
Stage 6 customer shopping experience, and Stage 7 admin marketplace management.

The platform is a local-development release, not a production deployment.

- Customer: registration/login, categories, shops, search, AI assistant, product
  detail, cart, COD checkout, orders, delivery tracking, wishlist and profile.
- Shop owner: shop profile/onboarding, product CRUD, prices, inventory,
  shop orders and business insights; setup CTAs for shop-less owners.
- Admin: users, shops, categories, products, orders and platform overview, plus
  marketplace analytics and the shop/product verification workflows.
- Cash on delivery only. No online payment, gateway or real-money capture exists.
- Backend suite **100 passed**, frontend suite **62 passed, typecheck and production
  build all pass**.
- Full browser QA passed for customer, shopkeeper and admin workflows with no
  white screens, uncaught JS errors, broken navigation or failed critical APIs.

## Quick start

### 1. Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux

pip install -r requirements.txt
copy .env.example .env          # Windows
# cp .env.example .env          # macOS/Linux
```

`SECRET_KEY` is mandatory. Generate and paste a fresh value into `backend/.env`:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Start the API:

```bash
python -m uvicorn app.main:app --reload --port 8010
```

- API base: <http://127.0.0.1:8010/api>
- Health: <http://127.0.0.1:8010/api/health>
- Swagger UI: <http://127.0.0.1:8010/docs>
- ReDoc: <http://127.0.0.1:8010/redoc>
- OpenAPI JSON: <http://127.0.0.1:8010/openapi.json>

Port 8010 is used because 8000 is occupied by an unrelated local service.

### 2. Frontend

```bash
cd frontend
npm install
copy .env.example .env.local    # Windows
# cp .env.example .env.local    # macOS/Linux
npm run dev
```

- Default dev URL: <http://localhost:5173>
- Stage 5 QA URL: <http://127.0.0.1:5175>
- The Vite dev server proxies `/api` to `http://127.0.0.1:8010`.

The frontend uses a **same-origin `/api` base URL by default**. In production,
put the frontend and backend behind one reverse proxy that forwards `/api` to
the FastAPI service. Only set `VITE_API_BASE_URL` to an absolute URL for a
genuinely cross-origin API. Vite variables are public, so never put secrets there.

Stage 5 QA used ports 5175/5176 because 5173/5174 were occupied by an unrelated
project on the development machine; this is not a product requirement.

## Environment configuration

Both examples are secret-free templates. No real `.env` file is included.

| Variable | Location | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | backend | SQLite URL by default; PostgreSQL URL supported |
| `SECRET_KEY` | backend | **Required** JWT signing key; generate locally |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | backend | Token lifetime (default 1440) |
| `SEED_DEMO_DATA` | backend | Opt-in demo seed (`false` by default) |
| `DEMO_ADMIN_PASSWORD` | backend | Password for seeded admin, env only |
| `DEMO_SHOPKEEPER_PASSWORD` | backend | Password for seeded shopkeepers, env only |
| `DEMO_CUSTOMER_PASSWORD` | backend | Password for seeded customers, env only |
| `DEMO_STAGE4_PASSWORD` | backend | Public Pune demo password override (development only) |
| `LLM_API_KEY` | backend | Optional LLM key; empty means deterministic fallback |
| `LLM_PROVIDER` / `LLM_MODEL` | backend | Optional provider/model (default `gemini`) |
| `CORS_ORIGINS` | backend | Comma-separated allowed frontend origins |
| `VITE_API_BASE_URL` | frontend | `/api` by default; override only for cross-origin APIs |
| `VITE_DEMO_LOGIN_PASSWORD` / `VITE_SHOW_DEMO_LOGIN` | frontend | Public development-only demo selector settings |

### Database setup

The API creates `backend/bazaar_ai.db` automatically on first start, applies an
idempotent SQLite migration, and seeds three roles and eight categories.
Restarting does not duplicate reference data. To use a different local database:

```text
DATABASE_URL=sqlite:///D:/College/BazaarAI/my_bazaar.db
```

To start clean, stop the server, delete that database file, and restart. This
destroys its data, so only do it for a disposable local database.

### Safe demo accounts

Demo data is opt-in. Set `SEED_DEMO_DATA=true` and supply the three legacy demo
passwords through the process environment or your local `.env` **before first
start** on an empty database. Those legacy passwords are never hardcoded.

| Role | Legacy seeded emails |
| --- | --- |
| Admin | `admin@bazaar.ai` |
| Shopkeeper | `shopkeeper@bazaar.ai`, `grocery@bazaar.ai`, `pharmacy@bazaar.ai`, `cafe@bazaar.ai` |
| Pending shopkeeper | `pending.store@bazaar.ai` |
| Customer | `customer@bazaar.ai`, `priya@example.com`, `abhinav@bazaar.ai` |

A separate **Pune demo** adds three role accounts
(`demo.customer@bazaar.ai`, `demo.owner@bazaar.ai`, `demo.admin@bazaar.ai`) and
five clearly labelled sample shops. Its password is supplied through the
environment-only variable `DEMO_STAGE4_PASSWORD` and is installed only when
`SEED_DEMO_DATA` is enabled; **users must configure their own local demo
password** rather than reusing any shared value. See
[Stage 4 Pune demo guide](docs/STAGE4_DEMO.md) for the data, location behaviour
and safety notes.

All Pune demo shops, sample inventory and approximate locations are **demo
data** and must not be presented as real businesses. Use these only on a local
machine. Do not enable `SEED_DEMO_DATA` in a shared or
public deployment, and do not commit real passwords or `.env` files. Rotate or
remove the seeded users before sharing the instance. Public registration can
create customer/shopkeeper accounts only; an admin creates further admins via
`POST /api/admin/users`.

## Main workflows

1. **Customer** — register or sign in -> browse categories/shops -> search or
   ask the AI assistant -> open a product -> add to cart -> checkout for one shop
   -> confirm COD order -> track delivery -> revisit orders, wishlist and profile.
2. **Shop owner** — sign in -> complete shop profile -> publish products with
   local image paths -> manage prices and inventory -> receive and progress
   orders -> review business insights.
   A newly registered shopkeeper with no shop sees setup CTAs instead of a blank
   dashboard, product list or order list; shop-only API calls are skipped until
   a shop exists.
3. **Admin** — sign in -> overview -> manage users, shops, categories, products,
   orders and platform analytics -> verify pending shops and moderate submitted
   products (approve or reject individual listings, then approve or reject the shop).
   Approving a shop publishes its pending product submissions; rejecting a product
   keeps it hidden even after shop approval. Products from unapproved shops never
   appear publicly.

State transitions are validated on both sides. Terminal states (`delivered`,
`cancelled`, `rejected`) cannot be changed, and UI dropdowns only offer valid
next states.

## AI assistant

The assistant works without an LLM key. `/api/ai/status` reports
`mode: catalogue_fallback` and this exact notice:

> No usable LLM API is configured; answers use deterministic, catalogue-grounded matching only.

Recommendations, budget baskets and comparisons come from live catalogue/stock
data. If the assistant service fails or returns no usable answer, the UI shows
the exact fallback line `No AI-generated answer was shown.` and never invents a
response. Optional `LLM_API_KEY`, `LLM_PROVIDER` and `LLM_MODEL` enable a
configured provider; no key is bundled with the project.

## Local image library

All catalogue images are local files in `frontend/public/images`:

- **23** product photographs in `images/products/`
- **9** representative shop covers in `images/shops/`
- **32** actual local files total

No catalogue image uses a remote URL. Product/shop request schemas reject remote
`http(s)://` image URLs with `422`, so shop forms instruct users to enter local
paths such as `/images/products/amul-taaza-1l.jpg`. Shop covers are
**representative category images**, explicitly not photographs of the named
businesses. Broken or missing files render the exact `Image unavailable` state.
See [docs/image_audit.md](docs/image_audit.md) for the mapping and verification
method, including its stated limitations.

## API documentation

- Interactive Swagger UI: <http://127.0.0.1:8010/docs>
- Generated endpoint reference: [docs/API_REFERENCE.md](docs/API_REFERENCE.md)
- Original design: [docs/API_PLAN.md](docs/API_PLAN.md)

Other project documents: [feature inventory](docs/FEATURE_INVENTORY.md),
[architecture](docs/ARCHITECTURE.md), [database design](docs/DATABASE_DESIGN.md),
[role access](docs/ROLE_ACCESS.md), [frontend plan](docs/FRONTEND_PLAN.md),
[image audit](docs/image_audit.md), the
[Stage 4 Pune demo guide](docs/STAGE4_DEMO.md), the
[Stage 5 completion report](docs/STAGE5_COMPLETION_REPORT.md) and the
[Stage 7 completion report](docs/STAGE7_COMPLETION_REPORT.md).

Successful list responses use `{ success, message, data, meta }`. Errors use a
consistent `{ success: false, error: { code, message }, detail }` envelope:
`401` unauthenticated, `403` wrong role, `404` missing/hidden resource,
`409` integrity conflict, `422` validation failure. All application routes are
under `/api`.

## Verification

Backend, from `backend/`:

```bash
python -m compileall -q app tests
python -c "from app.main import app; s=app.openapi(); print(app.title, app.version, len([p for p in s['paths'] if p.startswith('/api')]), 'paths')"
python -m pytest tests -q
```

Expected: `Bazaar AI 2.0.0 105 paths` and `100 passed, 2 warnings`.

Frontend, from `frontend/`:

```bash
npm run typecheck
npm test
npm run build
```

The frontend suite (`vitest`) currently passes **62 tests**, `typecheck` passes and
the production build passes.

Both pass. The production build emits `dist/`; serve it behind a reverse proxy
that maps `/api` to the backend.

Browser QA performed in Stage 5 (dev server `127.0.0.1:5175`, API proxied to
`127.0.0.1:8010`): landing page, registration/login, categories, shops, search,
assistant (success and simulated outage), product detail, cart, checkout/COD
order, order list/detail/tracking, wishlist, profile, every shopkeeper page with
and without a store, and every admin page. Console errors and critical request
failures were zero after fixes. A 360 px iframe check showed no horizontal
overflow and single-column layouts with a working mobile menu. Pixel-level
visual inspection and native device emulation were not available in this
environment; image accuracy relies on source metadata, automated screening,
browser load checks and hash comparison.

## Folder structure

```text
Bazaar_AI/
├── README.md
├── docs/
│   ├── FEATURE_INVENTORY.md
│   ├── ARCHITECTURE.md
│   ├── DATABASE_DESIGN.md
│   ├── ROLE_ACCESS.md
│   ├── API_PLAN.md
│   ├── API_REFERENCE.md          # generated from live OpenAPI
│   ├── FRONTEND_PLAN.md
│   ├── image_audit.md
│   ├── STAGE4_DEMO.md
│   ├── STAGE5_COMPLETION_REPORT.md
│   └── STAGE7_COMPLETION_REPORT.md
├── backend/
│   ├── .env.example              # secret-free template
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py               # app, lifespan, routers, error handlers, /api/health
│   │   ├── seed_data.py          # reference data + opt-in demo seed
│   │   ├── core/                 # config, database, security, responses, logging
│   │   ├── models/               # SQLAlchemy models
│   │   ├── schemas/              # Pydantic request/response schemas
│   │   ├── routers/              # auth, categories, stores, products, cart, orders,
│   │   │                         # delivery, analytics, ai, admin, wishlist, reviews, ...
│   │   └── services/             # ai, geo, cart, inventory, lists, notifications, storage
│   └── tests/                    # 100 pytest tests, including Stage 5 hardening and Stage 7 admin management
└── frontend/
    ├── .env.example              # secret-free template
    ├── package.json
    ├── index.html
    ├── vite.config.ts            # dev proxy /api -> 127.0.0.1:8010
    ├── tailwind.config.js
    ├── postcss.config.js
    ├── tsconfig.json
    ├── public/images/
    │   ├── products/             # 23 local product photos
    │   ├── shops/                # 9 representative local covers
    │   └── _verification/        # local image QA pages
    └── src/
        ├── main.tsx
        ├── App.tsx               # routes and role guards
        ├── index.css
        ├── components/           # layout, UI kit, cards, LocalImage, DashboardShell
        ├── hooks/                # useResource, useAllResource, useShopOverview
        ├── lib/                  # api, auth, cart, format, dashboardNav, orderStatus
        ├── pages/
        │   ├── AuthPages.tsx
        │   ├── LandingPage.tsx
        │   ├── customer/         # products, stores, assistant, cart, checkout, orders, ...
        │   ├── shop/             # dashboard, profile, products, inventory, prices, orders, analytics
        │   └── admin/            # dashboard, users, shops, categories, products, orders, analytics, shop detail
        └── types/api.ts
```

## Security notes

- `.env`, `.env.local`, databases, uploads, `node_modules` and `dist` are ignored.
- `SECRET_KEY` is mandatory and read only from the environment/local `.env`.
- JWT bearer tokens and bcrypt password hashing protect authenticated routes.
- Role and ownership checks isolate customer, shopkeeper and admin data; public
  catalogue/store reads hide pending or rejected stores and their unapproved
  products, and admin-only endpoints reject non-admin actors.
- Strict enums, validated status transitions, terminal-state immutability,
  idempotent restock and tracker rollback prevent invalid order mutations.
- Remote image URLs are rejected; only local `/images/...` paths are accepted.
- Checkout and direct order placement are cash-on-delivery only.
- No secrets, real credentials or external service keys are committed.

## Stage history

- **Stage 1** — approved foundation, design documents and safe templates.
- **Stage 2** — complete backend/database layer and contract tests.
- **Stage 3** — full customer, shopkeeper and admin frontend.
- **Stage 4** — catalogue-grounded AI assistant and verified local image library.
- **Stage 5** — integration, hardening, full browser QA and launch documentation.
- **Stage 6** — customer shopping experience: homepage, search/sort/filters, AI
  assistant chat and shopping list, cart/checkout, orders, tracking, wishlist.
- **Stage 7** — admin marketplace management: shop/product/user/order/category
  management, analytics, and the pending-shop/product approval workflow.

There is no remaining stage gate. Keep this as a local-development release unless
security, hosting and LLM configuration are reviewed for a public deployment.
