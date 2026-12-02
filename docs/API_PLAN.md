# Bazaar AI — API Plan (Stage 2)

All paths are mounted under `/api`. Interactive Swagger docs are available at
`/docs` when the backend is running. The current OpenAPI schema contains
**95 paths**.

## Response contracts

- Successful single-resource endpoints return the resource object.
- Selected list/mutation endpoints return a consistent envelope:
  `{"success": true, "data": ..., "message": "..."}`.
- Paginated endpoints return:
  `{"success": true, "data": [...], "meta": {"page", "page_size", "total", "total_pages", "has_next", "has_prev"}}`.
  Supported pagination/sorting parameters are `page`, `page_size`, `sort_by`
  and `sort_order` where the endpoint declares them.
- All HTTP errors use:
  `{"success": false, "error": {"code": <status>, "message": <detail>}, "detail": <detail>}`.
  Validation errors use code `422` and include a list of field errors in `detail`.

Authentication uses `Authorization: Bearer <jwt>`. Roles are `customer`,
`shopkeeper` and `admin`. Public registration can create only `customer` or
`shopkeeper`; admin accounts are created through `POST /api/admin/users`.

## Public / health

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/health` | Public | Real service health, platform name, tagline and version |

## Auth

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| POST | `/api/auth/register` | Public | Register customer/shopkeeper; bcrypt hash + JWT |
| POST | `/api/auth/login` | Public | Authenticate and return JWT |
| GET | `/api/auth/me` | Authenticated | Current user profile |

## Admin management (Stage 2)

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/admin/overview` | Admin | Platform counts summary |
| GET | `/api/admin/roles` | Admin | Role lookup rows |
| POST | `/api/admin/users` | Admin | Create customer/shopkeeper/admin account with hashed password |
| GET | `/api/admin/users` | Admin | Paginated/filterable user list |
| PUT | `/api/admin/users/{user_id}` | Admin | Change role, active state and profile fields |
| GET | `/api/admin/categories` | Admin | Paginated category list |
| GET | `/api/admin/notifications` | Admin | Paginated notification list, filterable by `user_id` |

## Categories

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/categories` | Public | Active categories |
| POST | `/api/categories` | Admin | Create category |
| PUT | `/api/categories/{cat_id}` | Admin | Update category |

## Shops (Stage 2 pagination and verification)

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/stores` | Public | Paginated approved shops; search/category/location filters |
| POST | `/api/stores` | Shopkeeper | Shop onboarding |
| GET | `/api/stores/my-store` | Shopkeeper | Own shop profile |
| PUT | `/api/stores/my-store` | Shopkeeper | Update own shop |
| GET | `/api/stores/admin/all` | Admin | Paginated shops by verification status |
| POST | `/api/stores/admin/{store_id}/verify` | Admin | Approve or reject; notifies owner |
| GET | `/api/stores/{store_id}` | Public | Shop details |

The Python class remains `Store` and API paths remain `/api/stores`, but the
physical table is `shops`.

## Products and catalogue (Stage 2)

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/products` | Public | Paginated catalogue with search, category, price, availability, sort |
| POST | `/api/products` | Shopkeeper | Add product; creates inventory and primary image |
| GET | `/api/products/store/low-stock` | Shopkeeper | Own low-stock items |
| GET | `/api/products/{product_id}` | Public | Product details |
| PUT | `/api/products/{product_id}` | Shopkeeper | Update own product and synced stock |
| DELETE | `/api/products/{product_id}` | Shopkeeper | Delete own product and dependent records |
| GET | `/api/products/{product_id}/images` | Public | Ordered image gallery |
| POST | `/api/products/{product_id}/images` | Shopkeeper | Add gallery image |
| DELETE | `/api/products/{product_id}/images/{image_id}` | Shopkeeper | Delete own gallery image |
| GET | `/api/products/{product_id}/inventory` | Shopkeeper | Inventory detail including available quantity |
| PUT | `/api/products/{product_id}/inventory` | Shopkeeper | Update quantity, thresholds and unit cost |
| PUT | `/api/products/{product_id}/price` | Shopkeeper | Update price, compare-at and cost price |

Catalogue filters include `search`, `category_name`, `store_id`, `min_price`,
`max_price`, `available_only`, `sort_by` and `sort_order`.

## Cart and checkout (Stage 2)

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/cart` | Authenticated | Current cart with subtotal/item count |
| POST | `/api/cart/items` | Authenticated | Add or merge item; validates stock |
| PUT | `/api/cart/items/{product_id}` | Authenticated | Change quantity |
| DELETE | `/api/cart/items/{product_id}` | Authenticated | Remove one item |
| DELETE | `/api/cart` | Authenticated | Clear cart |
| POST | `/api/cart/checkout` | Authenticated | Convert one shop's cart items into an order |

Checkout accepts `cash_on_delivery` only and requires an address for delivery
orders. No real-money payment is captured.

## Orders (Stage 2)

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| POST | `/api/orders` | Customer, Admin | Place order with stock validation (cash on delivery only) |
| GET | `/api/orders/my-orders` | Authenticated | Paginated own order history |
| GET | `/api/orders/store-orders` | Shopkeeper | Paginated own shop orders |
| GET | `/api/orders/admin/all` | Admin | Paginated all orders |
| GET | `/api/orders/{order_id}` | Authenticated | Own/shop/admin order detail |
| GET | `/api/orders/{order_id}/track` | Authenticated, scoped | Order and tracker status |
| PUT | `/api/orders/{order_id}/status` | Shopkeeper, Admin | Status/payment/notes update; restocks on cancel/reject |

Order placement decrements inventory and creates notifications. Cancellation or
rejection restocks the ordered quantities. No gateway is contacted and no
synthetic payment reference is produced.

## Customer profile and addresses (Stage 2)

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/customers/me` | Authenticated | Own profile |
| PUT | `/api/customers/me` | Authenticated | Update name/phone |
| GET | `/api/customers/addresses` | Authenticated | Own addresses |
| POST | `/api/customers/addresses` | Authenticated | Create address; first/default handling |
| GET | `/api/customers/addresses/{address_id}` | Authenticated, owned | Address detail |
| PUT | `/api/customers/addresses/{address_id}` | Authenticated, owned | Update address |
| DELETE | `/api/customers/addresses/{address_id}` | Authenticated, owned | Delete and promote replacement default |
| PUT | `/api/customers/addresses/{address_id}/default` | Authenticated, owned | Make address default |

## Reviews and ratings (Stage 2)

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/reviews` | Public | Paginated reviews; filter by `target_type`/`target_id` |
| POST | `/api/reviews` | Authenticated | Create shop or product review (1–5), one per target |
| DELETE | `/api/reviews/{review_id}` | Authenticated, owned/admin | Delete review |
| POST | `/api/reviews/{review_id}/approval?approved=<bool>` | Admin | Approve/hide review |

## Notifications (Stage 2)

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/notifications` | Authenticated | Paginated own notifications |
| GET | `/api/notifications/unread-count` | Authenticated | Unread count |
| POST | `/api/notifications/{notification_id}/read` | Authenticated, owned | Mark one read |
| POST | `/api/notifications/read-all` | Authenticated | Mark all own notifications read |

## Complaints

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| POST | `/api/complaints` | Customer, Admin | Submit complaint with optional validated image |
| GET | `/api/complaints/my` | Authenticated | Own complaints |
| GET | `/api/complaints/store` | Shopkeeper | Own shop complaints |
| GET | `/api/complaints/admin/all` | Admin | All complaints |
| PUT | `/api/complaints/{complaint_id}/status` | Shopkeeper, Admin | Validated status transition |
| POST | `/api/complaints/{complaint_id}/escalate` | Shopkeeper, Admin | Escalate to admin |

## AI engine

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/ai/languages` | Public | Supported assistant languages |
| POST | `/api/ai/chat` | Optional auth | Text/image shopping assistant |
| GET | `/api/ai/recommendations` | Authenticated | Personalized product suggestions |
| GET | `/api/ai/predictive-bi/{store_id}` | Shopkeeper/Admin, scoped | Sales BI and demand forecast |
| GET | `/api/ai/stock-alerts/{store_id}` | Shopkeeper/Admin, scoped | Low-stock and stockout alerts |
| POST | `/api/ai/analyze-complaint` | Public | Complaint classification and resolution guidance |
| GET | `/api/ai/budget-basket` | Public | Real in-stock basket within a budget |
| GET | `/api/ai/nearby-stores` | Public | Real-coordinate nearby store search |
| GET | `/api/ai/price-comparison` | Public | Cross-store live price comparison |
| POST | `/api/ai/generate-shopping-list` | Public | Generate item suggestions from text |
| GET | `/api/ai/list-completions/{list_id}` | Authenticated, owned | Complementary product suggestions |
| GET | `/api/ai/reviews/{store_id}` | Public | Rating aggregate and comments |

## Wishlist

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/wishlist` | Authenticated | Saved products |
| POST | `/api/wishlist` | Authenticated | Save product (`product_id`, `store_id`) |
| DELETE | `/api/wishlist/{entry_id}` | Authenticated | Remove saved product |
| POST | `/api/wishlist/{entry_id}/reorder` | Customer, Admin | Place a real order from a saved product |

## Offers

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/offers` | Public | Active offers, optionally by store |
| POST | `/api/offers` | Shopkeeper, Admin | Create offer |
| PUT | `/api/offers/{offer_id}` | Shopkeeper, Admin | Update offer |
| DELETE | `/api/offers/{offer_id}` | Shopkeeper, Admin | Delete offer |

## Delivery

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/delivery/order/{order_id}` | Customer/Shopkeeper/Admin, scoped | Tracker detail |
| GET | `/api/delivery/order/{order_id}/events` | Customer/Shopkeeper/Admin | Tracker history |
| GET | `/api/delivery/store/{store_id}` | Shopkeeper/Admin, scoped | Store trackers |
| POST | `/api/delivery/order/{order_id}/create` | Shopkeeper/Admin | Create tracker with first event |
| POST | `/api/delivery/{tracker_id}/update` | Shopkeeper/Admin | Real status/location update |
| POST | `/api/delivery/{tracker_id}/set-customer-location` | Shopkeeper/Admin | Set destination coordinates |

A scoped WebSocket endpoint is also available at
`/api/delivery/ws/{tracker_id}?token=<jwt>`.

## My Lists

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/lists` | Authenticated | Own lists |
| POST | `/api/lists` | Authenticated | Create list |
| GET | `/api/lists/templates` | Authenticated | Starter templates |
| POST | `/api/lists/from-template` | Authenticated | Create list from template |
| GET | `/api/lists/{list_id}` | Authenticated, owned | List detail |
| PUT | `/api/lists/{list_id}` | Authenticated, owned | Rename/categorize/favorite |
| DELETE | `/api/lists/{list_id}` | Authenticated, owned | Delete list |
| POST | `/api/lists/{list_id}/items` | Authenticated, owned | Add item |
| PUT | `/api/lists/{list_id}/items/{item_id}` | Authenticated, owned | Update item |
| POST | `/api/lists/{list_id}/items/{item_id}/toggle` | Authenticated, owned | Check/uncheck |
| DELETE | `/api/lists/{list_id}/items/{item_id}` | Authenticated, owned | Remove item |
| POST | `/api/lists/{list_id}/duplicate` | Authenticated, owned | Duplicate list |
| GET | `/api/lists/{list_id}/compare` | Authenticated, owned | Cross-store price comparison |
| GET | `/api/lists/{list_id}/estimate` | Authenticated, owned | Live total estimate |
| POST | `/api/lists/ai/generate` | Authenticated | Generate from text |
| POST | `/api/lists/ai/from-image` | Authenticated | Generate from image |
| GET | `/api/lists/ai/suggestions` | Public | Suggest starter items |
| GET | `/api/lists/{list_id}/stores` | Authenticated, owned | Nearby stores for a list |
| POST | `/api/lists/{list_id}/add-to-cart` | Authenticated, owned | Place order from checked items |

## Analytics

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/analytics/shopkeeper` | Shopkeeper | Own shop dashboard metrics |
| GET | `/api/analytics/shopkeeper/customers` | Shopkeeper | Own shop customers |
| GET | `/api/analytics/admin` | Admin | Platform overview |

## Suppliers

| Method | Path | Access | Purpose |
| --- | --- | --- | --- |
| GET | `/api/suppliers` | Shopkeeper | Own shop suppliers |
| POST | `/api/suppliers` | Shopkeeper | Add supplier |
| DELETE | `/api/suppliers/{supplier_id}` | Shopkeeper | Remove own supplier |
