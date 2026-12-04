# Stage 4 Pune demo guide

This guide describes the **small, opt-in Pune demo dataset** added after the
original Stage 1–5 work. It is for local development only.

## What is included

Five Pune listings are added, with **4–5 products each** (25 products total):

| Shop | Area | Category | Products |
| --- | --- | --- | --- |
| Burger King | Fatima Nagar, Pune | Restaurants | 5 |
| Kaka Halwai | Shewalwadi, Pune | Restaurants | 5 |
| Grahak Peth | Pune | Grocery | 5 |
| Venus Traders | FC Road, Pune | Stationery | 5 |
| Croma | Viman Nagar, Pune | Electronics | 5 |

Every shop description and every product description contains `DEMO DATA`.
Prices and stock figures are illustrative only, inventory is not live, and no
official business partnership is implied. Approximate locations use rounded
coordinates (three decimals, roughly locality-level); they are **not verified
premises coordinates**.

The customer demo has a saved address, three wishlist items and two labelled
sample orders. The shop owner is assigned exactly one shop — Burger King —
with three labelled sample orders, including a low-stock example
(`Chocolate Sundae`, quantity 2).

## Accounts

| Role | Email | Password |
| --- | --- | --- |
| Customer | `demo.customer@bazaar.ai` | Configured via `DEMO_STAGE4_PASSWORD` |
| Shop owner | `demo.owner@bazaar.ai` | Configured via `DEMO_STAGE4_PASSWORD` |
| Admin | `demo.admin@bazaar.ai` | Configured via `DEMO_STAGE4_PASSWORD` |

The demo password is **never hardcoded** in source or documentation. It must be
supplied through the local environment only — set `DEMO_STAGE4_PASSWORD` in the
backend environment before seeding, and set the matching `VITE_DEMO_LOGIN_PASSWORD`
in the frontend environment for the one-click demo selector. No default value is
applied; seeding refuses to run without a configured password. The generic legacy
demo accounts still use their own env-only passwords.

On the sign-in page, a development-only selector offers one-click access to
these three roles. It is hidden in production builds unless the explicit
`VITE_SHOW_DEMO_LOGIN=true` override is set for a controlled demo deployment.

## Enabling the seed

The Pune seed runs only when `SEED_DEMO_DATA=true`. It is idempotent: rows are
looked up by natural key and existing accounts, prices, stock and orders are
never overwritten or deleted.

Backend environment example:

```text
SECRET_KEY=<locally generated key>
SEED_DEMO_DATA=true
DEMO_ADMIN_PASSWORD=<existing generic demo password>
DEMO_SHOPKEEPER_PASSWORD=<existing generic demo password>
DEMO_CUSTOMER_PASSWORD=<existing generic demo password>
DEMO_STAGE4_PASSWORD=<configured demo password>
```

Restart the backend after changing these values. On an already-seeded database,
startup calls the Pune seeder again and only adds missing rows.

Frontend environment example (optional; the selector uses the configured demo
password):

```text
VITE_API_BASE_URL=/api
VITE_DEMO_LOGIN_PASSWORD=<configured demo password>
```

Do not enable this in a shared or public deployment. Do not commit `.env`
files or real credentials.

## Location behaviour

- Browser geolocation is requested only when **Use my location** is clicked.
- Coordinates are used for the current request/URL only and are never stored by
  BAZAAR AI or written to `localStorage`.
- Permission denial, unavailable position and timeout each show a clear
  message; users can continue browsing without a location.
- Manual fallback presets are labelled **approximate demo location**:
  Pune centre, Fatima Nagar, Shewalwadi, FC Road and Viman Nagar.
- Nearby results are sorted nearest-first and filtered by radius on the
  backend. Changing the location or radius re-runs the search.
- Automated tests use fixed mock coordinates only. They never read or persist
  a real user location.

## Verification

```bash
# backend
python -m pytest tests/test_stage4_pune_demo.py -q

# frontend
npm test -- --run tests/stage4_demo.test.tsx
npm run typecheck
npm run build
```

The Stage 1, Stage 2 and Stage 3 regression suites remain in place and are
included in the full backend/frontend runs.
