# BAZAAR AI — Stage 5 completion report

**Date:** 29 November 2026
**Scope:** Full integration, QA, critical/high bug fixes, launch documentation and
final sign-off for the BAZAAR AI local-development release.
**Project:** `D:\College\BazaarAI\Bazaar_AI`
**QA runtime:** frontend `http://127.0.0.1:5175/`, backend `http://127.0.0.1:8010/api`

## 1. Objective and outcome

Stage 5 integrated the completed Stage 3 frontend and Stage 4 backend/AI/image
work, exercised all three role workflows in a real browser, fixed every
critical/high issue found, hardened API behaviour, and prepared launch docs.
No Stage 3/4 feature was reimplemented or removed. **Stage 5 is complete.**

## 2. Delivered changes

### Backend hardening

- Strict `Literal` types for `OrderCreate.order_type` and `OrderStatusUpdate.status`.
- Validated order transitions with terminal-state immutability; stop copying
  notes/status into a final order; idempotent restock; tracker rollback on failure.
- Order placement restricted to customer/admin; shopkeeper-only store-order
  listing restricted to shopkeepers.
- Delivery tracking ownership checks, WebSocket store checks and coordinate
  validation.
- Cart checkout and list add-to-cart restricted to customer/admin with COD-only literals.
- Global `ValidationError`/`IntegrityError` handlers returning the standard
  `{ success:false, error:{code,message}, detail }` envelope (`422`/`409`).
- Shopkeeper analytics naive/aware datetime bug fixed (no more 500 on SQLite).
- Public store detail and public product list/detail now hide pending/rejected
  stores and their products; owners and admins retain access.
- Store radius filtering now applies even with a category filter.
- Store update schema accepts validated latitude/longitude.
- Request schemas reject remote `http(s)://` image URLs for products, product
  gallery images and store banner/logo; only local `/images/...` paths are accepted.
- Regression file `tests/test_stage5_hardening.py` covers analytics, delivery
  ownership/WebSocket rejection, order transitions/restock, role/type
  validation, public visibility, radius+category, and remote image rejection.

### Frontend fixes

- No-store shopkeepers now get setup CTAs on dashboard, analytics, products and
  orders instead of a blank state; shop-only API calls are skipped until a shop exists.
- Add product is disabled until the shop profile loads; a clear setup message renders.
- Shop/product forms now instruct local `/images/...` paths and validate before submit;
  remote URLs are rejected client-side as well as server-side.
- Auth redirects preserve `pathname + search`, so `/checkout?shop_id=…` returns
  to the correct checkout after login.
- Role model made consistent: cart, wishlist and order history are customer
  entitlements; shopkeeper/admin navigation points to their dashboards; shopping
  controls show a clear "Customers only" state for management roles; footer links
  follow the same rules. Login lands on the role's home page.
- Shopkeeper/admin status dropdowns now offer only backend-valid transitions and
  disable saving on terminal states via shared `src/lib/orderStatus.ts`.
- Default API base changed to same-origin `/api`; Vite dev proxy targets
  `127.0.0.1:8010`; new secret-free `frontend/.env.example`.
- Products page accepts the `q` search parameter from AI suggestion links.
- Wishlist shows the real shop name from `/api/stores` instead of a raw shop ID.

### Documentation

- Rewrote `README.md` for Stage 5: quick start, env/database setup, safe demo
  accounts, all three workflows, AI fallback, local image policy, API docs,
  verification commands, folder structure and security notes.
- Generated `docs/API_REFERENCE.md` from the live OpenAPI schema (96 paths).
- Updated `backend/.env.example` CORS origins for Stage 5 QA ports.
- This report plus the existing `docs/image_audit.md`.

## 3. Verification results

| Check | Command / method | Result |
| --- | --- | --- |
| Backend suite | `python -m pytest tests -q` | **55 passed, 1 warning** (153.00s); warning is the Starlette `httpx` deprecation notice |
| Stage 5 regressions | `python -m pytest tests/test_stage5_hardening.py -q` | **8 passed** |
| Backend compile | `python -m compileall -q app tests` | pass |
| OpenAPI | `app.openapi()` | `Bazaar AI 2.0.0`, **96** `/api` paths |
| Frontend typecheck | `npm run typecheck` | pass |
| Production build | `npm run build` | pass; Vite 8.4.0, 1613 modules, ~3.4–5.7s |
| Runtime health | `/api/health`, frontend HTTP | `healthy`, `200` |
| AI status | `/api/ai/status` | `configured=false`, `mode=catalogue_fallback`, exact notice |

## 4. Browser QA (real Chromium, console + network captured)

| Area | Covered | Result |
| --- | --- | --- |
| Landing | live health, 8 categories, 23 products, 8 shops | rendered, no console errors |
| Auth | customer register/login, role login for shopkeeper/admin, `/auth/me` | 200, correct role |
| Discovery | categories, shops, search, product detail | rendered, no errors |
| Assistant | success response + simulated 503 outage | correct catalogue answer; exact `No AI-generated answer was shown.` on outage |
| Cart | add, badge, qty, remove, clear, shop grouping | worked |
| Checkout/order | address, COD placement, order detail and tracking panel | order `ORD-1129-08A88`, ₹270, cart cleared, no errors |
| Orders | order list and detail | rendered new order with live status |
| Wishlist | add, list, real shop name, reorder/remove controls | worked |
| Profile | profile & addresses | rendered, no errors |
| Shopkeeper (with store) | dashboard, profile, products, inventory, prices, orders, analytics | all rendered; analytics figures present, no 500 |
| Shopkeeper (no store) | dashboard, analytics, products, orders, inventory, prices | setup CTAs rendered; no blank screen and no stray 404 after fix |
| Admin | dashboard, users, shops, categories, products, orders | all rendered, no console errors |
| Authorization | 401 anonymous cart, 403 role misuse, 422 enums/enums/remote image, 404 hidden store | consistent envelopes |
| Images | 11/11 product images loaded after scroll, broken-src fallback | no broken images; exact `Image unavailable` state |
| Responsive | 360 px iframe of products page | no horizontal overflow, single-column grids, mobile menu present |

Dev-only `net::ERR_ABORTED` entries from React StrictMode's duplicate initial
effects were followed by successful retries; the production build does not
double-invoke. No uncaught JS error, white screen, broken navigation or failed
critical API request remained after fixes.

## 5. Issues found and fixed during QA

1. `/shop/orders` requested `/api/orders/store-orders` for storeless shopkeepers → 404 console error. Request now gated on store data.
2. `/shop/inventory` requested `/api/products/store/low-stock` for storeless shopkeepers → 404 console error. Request now gated on store data, and loading/error states gated too.
3. Wishlist displayed `Shop #<id>` instead of a shop name → now resolves names from `/api/stores`.
4. Earlier audit items also fixed: no-store blank analytics, disabled Add product without CTA, remote image URL guidance, dropped checkout query string, role-inconsistent shopping UI, invalid status dropdown options, hidden pending catalogue, radius+category bug, naive/aware analytics crash, order/status validation gaps and image URL policy mismatch.

## 6. Honest limitations and not-claimed items

- Pixel-level visual inspection by the reviewing model was unavailable. Image
  accuracy rests on source metadata, automated person/face/hand/object screening,
  browser load checks and byte/perceptual-hash comparison (see `docs/image_audit.md`).
- Native device emulation was unavailable; responsive verification used a 360 px
  iframe plus source review, not a real phone profile or touch device.
- The LLM provider is not configured in this runtime. Configured-provider responses
  were not exercised; only the deterministic catalogue fallback and the failure path
  were verified.
- This is a local-development release. No production hosting, TLS, reverse-proxy
  deployment or public LLM key was configured or tested.
- No VCS/repository is configured; all changes are uncommitted on disk. No real
  `.env` file exists; demo passwords were supplied only to temporary local processes.
- Demo data is opt-in and intended for local QA only.

## 7. Sign-off

Backend tests, frontend typecheck/build, live API smoke, and browser E2E for all
three roles pass with no remaining critical or high defects. Launch documentation
and the generated API reference are in place. **Stage 5 is complete and handed off
as a local-development build.**
