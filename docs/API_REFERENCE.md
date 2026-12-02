# BAZAAR AI — API Reference

Generated from the live OpenAPI schema at /openapi.json. Interactive docs: /docs, /redoc.

All application endpoints are mounted under /api. Successful list responses use { success, message, data, meta }; errors use { success: false, error: { code, message }, detail }.

## /api/admin/categories

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Categories Admin | Yes |

## /api/admin/notifications

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List All Notifications | Yes |

## /api/admin/overview

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Admin Overview | Yes |

## /api/admin/roles

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Roles | Yes |

## /api/admin/users

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Users | Yes |
| POST | Create User | Yes |

## /api/admin/users/{user_id}

| Method | Summary | Auth |
| --- | --- | --- |
| PUT | Update User | Yes |

## /api/ai/analyze-complaint

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Analyze Complaint | Public |

## /api/ai/budget-basket

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Budget Basket | Public |

## /api/ai/chat

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Chat | Yes |

## /api/ai/generate-shopping-list

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Generate Shopping List | Public |

## /api/ai/languages

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Supported Languages | Public |

## /api/ai/list-completions/{list_id}

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Completions | Yes |

## /api/ai/nearby-stores

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Nearby Stores | Public |

## /api/ai/predictive-bi/{store_id}

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Predictive Bi | Yes |

## /api/ai/price-comparison

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Price Comparison | Public |

## /api/ai/recommendations

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Recommendations | Yes |

## /api/ai/reviews/{store_id}

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Store Reviews | Public |

## /api/ai/status

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Ai Status | Public |

## /api/ai/stock-alerts/{store_id}

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Stock Alerts | Yes |

## /api/analytics/admin

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Admin Analytics | Yes |

## /api/analytics/shopkeeper

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Shopkeeper Analytics | Yes |

## /api/analytics/shopkeeper/customers

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Shopkeeper Customers | Yes |

## /api/auth/login

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Login | Public |

## /api/auth/me

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Current User Profile | Yes |

## /api/auth/register

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Register | Public |

## /api/cart

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Clear My Cart | Yes |
| GET | Get Cart | Yes |

## /api/cart/checkout

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Checkout Cart | Yes |

## /api/cart/items

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Add Cart Item | Yes |

## /api/cart/items/{product_id}

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Delete Cart Item | Yes |
| PUT | Update Cart Item | Yes |

## /api/categories

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Categories | Public |
| POST | Create Category | Yes |

## /api/categories/{cat_id}

| Method | Summary | Auth |
| --- | --- | --- |
| PUT | Update Category | Yes |

## /api/complaints

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Submit Complaint | Yes |

## /api/complaints/admin/all

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get All Complaints Admin | Yes |

## /api/complaints/my

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get My Complaints | Yes |

## /api/complaints/store

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Store Complaints | Yes |

## /api/complaints/{complaint_id}/escalate

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Escalate Complaint | Yes |

## /api/complaints/{complaint_id}/status

| Method | Summary | Auth |
| --- | --- | --- |
| PUT | Update Complaint Status | Yes |

## /api/customers/addresses

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Addresses | Yes |
| POST | Create Address | Yes |

## /api/customers/addresses/{address_id}

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Delete Address | Yes |
| GET | Get Address | Yes |
| PUT | Update Address | Yes |

## /api/customers/addresses/{address_id}/default

| Method | Summary | Auth |
| --- | --- | --- |
| PUT | Set Default Address | Yes |

## /api/customers/me

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Profile | Yes |
| PUT | Update Profile | Yes |

## /api/delivery/order/{order_id}

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Delivery For Order | Yes |

## /api/delivery/order/{order_id}/create

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Create Tracker For Order | Yes |

## /api/delivery/order/{order_id}/events

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Delivery Events | Yes |

## /api/delivery/store/{store_id}

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Delivery For Store | Yes |

## /api/delivery/{tracker_id}/set-customer-location

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Set Customer Location | Yes |

## /api/delivery/{tracker_id}/update

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Update Tracker | Yes |

## /api/health

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Health Check | Public |

## /api/lists

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get My Lists | Yes |
| POST | Create List | Yes |

## /api/lists/ai/from-image

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Create List From Image | Yes |

## /api/lists/ai/generate

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Generate List From Text | Yes |

## /api/lists/ai/suggestions

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Ai Suggestions | Public |

## /api/lists/from-template

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Create From Template | Yes |

## /api/lists/templates

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Templates | Public |

## /api/lists/{list_id}

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Delete List | Yes |
| GET | Get List | Yes |
| PUT | Update List | Yes |

## /api/lists/{list_id}/add-to-cart

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Add To Cart | Yes |

## /api/lists/{list_id}/compare

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Compare Prices | Yes |

## /api/lists/{list_id}/duplicate

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Duplicate List | Yes |

## /api/lists/{list_id}/estimate

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Estimate | Yes |

## /api/lists/{list_id}/items

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Add Item | Yes |

## /api/lists/{list_id}/items/{item_id}

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Delete Item | Yes |
| PUT | Update Item | Yes |

## /api/lists/{list_id}/items/{item_id}/toggle

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Toggle Item | Yes |

## /api/lists/{list_id}/stores

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Nearby Stores | Yes |

## /api/notifications

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Notifications | Yes |

## /api/notifications/read-all

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Mark All Read | Yes |

## /api/notifications/unread-count

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Unread Count | Yes |

## /api/notifications/{notification_id}/read

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Mark Read | Yes |

## /api/offers

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Offers | Yes |
| POST | Create Offer | Yes |

## /api/offers/{offer_id}

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Delete Offer | Yes |
| PUT | Update Offer | Yes |

## /api/orders

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Place Order | Yes |

## /api/orders/admin/all

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Admin Orders | Yes |

## /api/orders/my-orders

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Customer Orders | Yes |

## /api/orders/store-orders

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Storekeeper Orders | Yes |

## /api/orders/{order_id}

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Order By Id | Yes |

## /api/orders/{order_id}/status

| Method | Summary | Auth |
| --- | --- | --- |
| PUT | Update Order Status | Yes |

## /api/orders/{order_id}/track

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Track Order | Yes |

## /api/products

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Products | Yes |
| POST | Create Product | Yes |

## /api/products/store/low-stock

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Low Stock Products | Yes |

## /api/products/{product_id}

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Delete Product | Yes |
| GET | Get Product Details | Yes |
| PUT | Update Product | Yes |

## /api/products/{product_id}/images

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Product Images | Public |
| POST | Add Product Image | Yes |

## /api/products/{product_id}/images/{image_id}

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Delete Product Image | Yes |

## /api/products/{product_id}/inventory

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Inventory | Public |
| PUT | Update Inventory | Yes |

## /api/products/{product_id}/price

| Method | Summary | Auth |
| --- | --- | --- |
| PUT | Update Product Price | Yes |

## /api/reviews

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Reviews | Public |
| POST | Create Review | Yes |

## /api/reviews/{review_id}

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Delete Review | Yes |

## /api/reviews/{review_id}/approval

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Set Review Approval | Yes |

## /api/stores

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List Stores | Public |
| POST | Onboard Store | Yes |

## /api/stores/admin/all

| Method | Summary | Auth |
| --- | --- | --- |
| GET | List All Stores Admin | Yes |

## /api/stores/admin/{store_id}/verify

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Verify Store Admin | Yes |

## /api/stores/my-store

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get My Store | Yes |
| PUT | Update My Store | Yes |

## /api/stores/{store_id}

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Store Details | Yes |

## /api/suppliers

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get Suppliers | Yes |
| POST | Create Supplier | Yes |

## /api/suppliers/{supplier_id}

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Delete Supplier | Yes |

## /api/wishlist

| Method | Summary | Auth |
| --- | --- | --- |
| GET | Get My Wishlist | Yes |
| POST | Add To Wishlist | Yes |

## /api/wishlist/{entry_id}

| Method | Summary | Auth |
| --- | --- | --- |
| DELETE | Remove From Wishlist | Yes |

## /api/wishlist/{entry_id}/reorder

| Method | Summary | Auth |
| --- | --- | --- |
| POST | Reorder Wishlist Item | Yes |
