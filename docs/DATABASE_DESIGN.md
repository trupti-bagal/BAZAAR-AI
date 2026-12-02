# Bazaar AI — Database Design (Stage 2)

Database: SQLite for development (`backend/bazaar_ai.db`). Models use standard
SQLAlchemy types so the schema is portable to PostgreSQL via `DATABASE_URL`.

## Stage 2 summary

Stage 2 adds the missing commerce tables and hardens the Stage 1 schema:

- physical table `shops` (Python class `Store`, alias `Shop`);
- physical table `reviews` (Python class `StoreReview`, alias `Review`) for
  unified shop and product reviews;
- `roles` lookup linked to `users.role_id` while keeping the Stage 1
  `users.role` string for compatibility;
- `product_images`, `inventory`, `carts`, `cart_items`, `addresses` and
  `notifications`;
- check constraints, unique constraints, indexes and foreign keys on new and
  existing transactional tables;
- idempotent migration from the legacy `stores`/`store_reviews` schema.

## Entity relationship diagram

```mermaid
erDiagram
    ROLES ||--o{ USERS : classifies
    USERS ||--o{ SHOPS : owns
    USERS ||--o{ ORDERS : places
    USERS ||--o| CARTS : has
    USERS ||--o{ ADDRESSES : saves
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ REVIEWS : writes
    USERS ||--o{ CUSTOMER_WISHLIST : saves
    USERS ||--o{ COMPLAINTS : files
    USERS ||--o| CUSTOMER_PREFERENCES : configures
    USERS ||--o{ CUSTOMER_SHOPPING_LISTS : owns
    CATEGORIES ||--o{ SHOPS : classifies
    SHOPS ||--o{ PRODUCTS : lists
    SHOPS ||--o{ ORDERS : receives
    SHOPS ||--o{ SUPPLIERS : uses
    SHOPS ||--o{ STORE_OFFERS : publishes
    SHOPS ||--o{ REVIEWS : receives
    SHOPS ||--o{ DELIVERY_TRACKERS : tracks
    PRODUCTS ||--o{ PRODUCT_IMAGES : displays
    PRODUCTS ||--o| INVENTORY : stocked_by
    PRODUCTS ||--o{ CART_ITEMS : selected_in
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    PRODUCTS ||--o{ REVIEWS : rated_as
    PRODUCTS ||--o{ CUSTOMER_WISHLIST : saved_as
    PRODUCTS ||--o{ STORE_OFFERS : optional_target
    CARTS ||--o{ CART_ITEMS : contains
    ORDERS ||--o{ ORDER_ITEMS : contains
    ORDERS ||--o| DELIVERY_TRACKERS : tracked_by
    ORDERS ||--o{ COMPLAINTS : about
    DELIVERY_TRACKERS ||--o{ DELIVERY_EVENTS : emits
    CUSTOMER_SHOPPING_LISTS ||--o{ CUSTOMER_SHOPPING_LIST_ITEMS : contains
```

## Required Stage 2 tables

| Table | Purpose | Key fields / relationships |
| --- | --- | --- |
| `users` | Identity and role | unique `email`, bcrypt `hashed_password`, `role`, `role_id` → `roles.id`, `is_active` |
| `roles` | Role lookup | unique `name` (`customer`, `shopkeeper`, `admin`) |
| `shops` | Shop profile and verification | FK `shopkeeper_id`, FK `category_id`, coordinates, `verification_status`, fulfilment settings |
| `categories` | Eight business categories | unique `name`, unique `slug`, `icon`, `is_active` |
| `products` | Per-shop catalogue | FK `shop_id` (`store_id` column), price/cost fields, stock fields, `image_url`, `unit` |
| `product_images` | Product gallery | FK `product_id`, `image_url`, `sort_order`, `is_primary` |
| `inventory` | Stock bookkeeping | unique FK `product_id`, `quantity`, `reserved_quantity`, `low_stock_threshold`, `reorder_level`, `unit_cost` |
| `carts` | One active cart per customer | unique FK `customer_id`, timestamps |
| `cart_items` | Cart lines | FK `cart_id`, FK `product_id`, `quantity`, `unit_price`; unique `(cart_id, product_id)` |
| `orders` | Purchase transactions | FKs `customer_id`/`shop_id`, `order_number`, totals, `status`, payment fields |
| `order_items` | Order line snapshots | FK `order_id`, nullable FK `product_id`, `product_name`, `unit_price`, `quantity`, `total_price` |
| `addresses` | Customer delivery addresses | FK `user_id`, label/line/city/state/pincode, `is_default` |
| `reviews` | Unified shop/product reviews | FKs `shop_id`/`product_id`/`customer_id`, `review_type`, 1–5 `rating`, `is_approved` |
| `customer_wishlist` | Saved products | FKs `customer_id`/`shop_id`/`product_id`, `created_at` |
| `notifications` | Persistent in-app messages | FK `user_id`, `type`, `title`, `message`, `is_read`, `related_entity`/`related_id` |

## Retained Stage 1 support tables

| Table | Purpose |
| --- | --- |
| `complaints` | Grievance tickets linked to customers, orders and shops |
| `suppliers` | Shopkeeper vendor directory |
| `platform_settings` | Platform key/value configuration |
| `store_offers` | Store-wide or product-specific discounts |
| `delivery_trackers` | One tracker per order with partner location and ETA |
| `delivery_events` | Ordered delivery status/location history |
| `customer_preferences` | Personalization cache (one row per customer) |
| `customer_shopping_lists` | Saved shopping lists |
| `customer_shopping_list_items` | Lines within saved lists |

## Migration behaviour

`migrate_database()` is safe to run repeatedly:

1. Renames `stores` → `shops` and `store_reviews` → `reviews` when legacy names exist.
2. Creates missing tables from SQLAlchemy metadata.
3. Adds missing columns to existing SQLite tables without dropping data.
4. Rebuilds the `products` foreign key when it still points at the old `stores` table.
5. Backfills `reviews.review_type` and role links during seeding.

Verified against a copied legacy database: table renames succeed, `products` rows
are preserved, and a second migration reports zero changes.

## Important design choices

- The `Store` Python class and `/api/stores` API paths are retained for
  compatibility; the physical table is `shops`. `Shop` and `Review` aliases are
  exported for new code.
- `users.role` remains the fast authorization mirror; `users.role_id` is the
  normalized relationship used by reporting and admin tools.
- `order_items` stores product name and unit price snapshots, so later catalogue
  edits cannot rewrite order history.
- Cart checkout and direct order placement validate against `inventory`, decrement
  stock on placement, and restock cancelled/rejected orders.
- `delivery_trackers.order_id` is unique: a clear one-to-one relationship.
- `customer_preferences.customer_id` is unique: one preference row per customer.
- JSON preference fields are stored as `Text` in SQLite and parsed defensively.
- Common query indexes cover shop/category listings, order dates, review targets,
  complaint status and list ownership.
- Passwords are stored only as bcrypt hashes. Reference data is seeded on every
  startup; demo rows are opt-in via `SEED_DEMO_DATA` and environment-supplied passwords.
