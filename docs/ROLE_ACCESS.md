# Bazaar AI — Role Plan (Stage 2)

## Roles

| Role | Primary responsibility |
| --- | --- |
| `customer` | Discover shops, shop, track orders, manage addresses, raise complaints, save lists/wishlist |
| `shopkeeper` | Manage one shop, catalogue, inventory, orders, offers, suppliers, delivery and BI |
| `admin` | Verify shops, manage users, oversee platform analytics, complaints and all orders |

Authentication uses JWT bearer tokens. `require_role([...])` enforces server-side
access; hiding a UI control is never the only guard. The three roles are stored
in the `roles` table and mirrored by `users.role` for fast compatibility checks.

## Capability matrix

| Capability | Customer | Shopkeeper | Admin |
| --- | :---: | :---: | :---: |
| Self-register | Yes | Yes | No |
| Login | Yes | Yes | Yes |
| Create users through admin API | — | — | Yes |
| Browse approved shops and products | Yes | Yes | Yes |
| Use AI chat, price comparison, nearby stores | Yes | Yes | Yes |
| Manage own shop profile | — | Yes | — |
| Add/update/delete own catalogue and gallery | — | Yes | — |
| Manage inventory and prices | — | Own shop only | — |
| Manage own cart and checkout | Yes | — | — |
| View supplier directory | — | Yes | — |
| Create/update/delete offers | — | Own shop only | Any shop |
| Place orders | Yes | — | Yes |
| View own order history | Yes | — | — |
| View own shop orders | — | Yes | — |
| View all platform orders | — | — | Yes |
| Track allowed order | Own orders | Own shop | Any |
| Update order status | — | Own shop only | Yes |
| Manage own addresses/reviews/notifications | Yes | Yes | Yes |
| Hide/approve reviews | — | — | Yes |
| Submit complaints | Yes | — | Yes |
| View own complaints | Yes | — | — |
| View own shop complaints | — | Yes | — |
| View all complaints | — | — | Yes |
| Resolve / escalate complaints | — | Own shop only | Yes |
| AI predictive BI and stock alerts | — | Own shop only | Any shop |
| Verify / reject shops | — | — | Yes |
| Create / update categories | — | — | Yes |
| Platform analytics and overview | — | — | Yes |
| Wishlist and shopping lists | Yes | — | — |
| Delivery tracking view | Own orders | Own shop | Any |
| Delivery status/location updates | — | Own shop only | Yes |

## Ownership rules

- Shopkeepers are resolved to their shop via `shops.shopkeeper_id`; they cannot
  act on another shop's catalogue, inventory, orders, complaints, offers or trackers.
- Customers are scoped by `customer_id` for carts, orders, addresses, notifications,
  reviews, complaints, lists, wishlist and preference-backed recommendations.
- Admin is the only role that can approve shops, create admin accounts or view
  platform-wide data.
- WebSocket delivery clients are scoped by tracker ownership before streaming.

## Registration note

Public registration accepts only `customer` or `shopkeeper`; a request for
`admin` returns `403`. Admin accounts must be created by an existing admin via
`POST /api/admin/users`. This is enforced server-side, not only in the UI.
