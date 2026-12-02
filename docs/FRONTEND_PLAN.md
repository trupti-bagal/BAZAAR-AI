# Bazaar AI — Frontend Page Plan

## Stage 1 implemented shell

`frontend/src/App.tsx` provides the verified foundation:

- branded header with the official tagline,
- hero explaining the platform scope,
- live `/api/health` card with loading, connected and offline states,
- eight-category overview,
- foundation summary,
- setup instructions and footer.

There are no placeholder forms, fake dashboards or dummy success messages.

## Planned page structure (Stage 2)

```text
/                         Public landing and category directory
/auth/login               Login
/auth/register            Registration (customer self-serve; staff by invitation)
/stores                   Store directory with category/search/location filters
/stores/:id               Store profile, catalogue, offers, reviews
/cart                     Cart and checkout
/orders                   Customer order history
/orders/:id               Order detail and delivery tracking
/complaints               Customer complaint list and new complaint form
/complaints/:id           Complaint conversation/status
/wishlist                 Saved products
/lists                    Shopping lists and templates
/lists/:id                List items, estimate, comparison, nearby stores
/assistant                Multilingual AI shopping assistant

/shopkeeper/onboarding    Store setup
/shopkeeper/dashboard     Sales, active orders, low-stock summary
/shopkeeper/products      Catalogue CRUD
/shopkeeper/orders        Incoming orders and status workflow
/shopkeeper/offers        Offers
/shopkeeper/suppliers     Supplier directory
/shopkeeper/complaints    Store complaints
/shopkeeper/delivery      Tracker management
/shopkeeper/insights      AI predictive BI and alerts

/admin/login              Admin sign-in (same auth API)
/admin/dashboard          Platform analytics
/admin/stores             Verification queue
/admin/orders             All orders
/admin/complaints         Escalated complaints
/admin/categories         Category management
```

## Shared UI foundations for Stage 2

- Typed API client in `src/lib/api.ts` (`apiRequest`, token header, error parsing).
- Auth context with JWT storage, role guards and route-level redirects.
- Reusable layout: sidebar for dashboards, top bar for public/customer pages.
- Components: `StoreCard`, `ProductCard`, `OrderTimeline`, `StatusBadge`,
  `EmptyState`, `ErrorState`, `ConfirmDialog`, `ImageUpload`.
- Forms use server validation responses; no client-only success states.
- Tailwind theme tokens are defined in `tailwind.config.js`.

## Design principles

- Mobile-first, readable contrast, clear status colours.
- Every mutation waits for a successful API response before changing UI state.
- Permission-aware rendering, always backed by server-side role checks.
- Accessible labels and keyboard-operable controls.
