"""Reviews, notifications, customer addresses and admin management tests."""

from app.core.security import verify_password
from app.models.models import Address, Notification, Store, StoreReview, User
from tests.conftest import (
    ADMIN_PASSWORD,
    ADDRESS_PAYLOAD,
    TEST_PASSWORD,
    create_product,
    create_shop_with_owner,
    login,
    make_admin,
    register_user,
    unique_email,
)


def test_store_and_product_reviews_with_rating_aggregate(client, db):
    shop = create_shop_with_owner(client)
    product = create_product(client, shop["shop_headers"])
    customer_headers, customer = register_user(client, "reviewer")
    other_headers, _ = register_user(client, "otherreviewer")

    store_review = client.post(
        "/api/reviews",
        headers=customer_headers,
        json={"target_type": "store", "target_id": shop["store"]["id"], "rating": 5, "comment": "Excellent"},
    )
    assert store_review.status_code == 201, store_review.text
    assert store_review.json()["review_type"] == "store"

    product_review = client.post(
        "/api/reviews",
        headers=customer_headers,
        json={"target_type": "product", "target_id": product["id"], "rating": 4, "comment": "Good value"},
    )
    assert product_review.status_code == 201

    duplicate = client.post(
        "/api/reviews",
        headers=customer_headers,
        json={"target_type": "store", "target_id": shop["store"]["id"], "rating": 2},
    )
    assert duplicate.status_code == 409

    invalid = client.post(
        "/api/reviews",
        headers=customer_headers,
        json={"target_type": "store", "target_id": shop["store"]["id"] + 9999, "rating": 6},
    )
    assert invalid.status_code == 422

    store_reviews = client.get(
        "/api/reviews",
        params={"target_type": "store", "target_id": shop["store"]["id"]},
    ).json()
    assert store_reviews["meta"]["total"] == 1
    assert store_reviews["data"][0]["customer_name"] == customer["full_name"]

    product_reviews = client.get(
        "/api/reviews",
        params={"target_type": "product", "target_id": product["id"]},
    ).json()
    assert product_reviews["meta"]["total"] == 1

    db.expire_all()
    assert db.query(Store).filter(Store.id == shop["store"]["id"]).one().rating == 5.0

    review_id = product_review.json()["id"]
    forbidden_delete = client.delete(f"/api/reviews/{review_id}", headers=other_headers)
    assert forbidden_delete.status_code == 403

    approval = client.post(
        f"/api/reviews/{review_id}/approval?approved=false",
        headers=shop["admin_headers"],
    )
    assert approval.status_code == 200
    assert approval.json()["is_approved"] is False

    hidden = client.get(
        "/api/reviews",
        params={"target_type": "product", "target_id": product["id"]},
    ).json()
    assert hidden["meta"]["total"] == 0

    owner_delete = client.delete(f"/api/reviews/{review_id}", headers=customer_headers)
    assert owner_delete.status_code == 200
    db.expire_all()
    assert db.query(StoreReview).filter(StoreReview.id == review_id).first() is None


def test_notifications_are_persistent_and_role_scoped(client, db):
    headers, user = register_user(client, "notify")
    admin_headers, _ = make_admin(client)

    unread = client.get("/api/notifications/unread-count", headers=headers)
    assert unread.status_code == 200
    assert unread.json()["unread"] >= 1

    listed = client.get("/api/notifications", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["success"] is True
    welcome = next(item for item in listed.json()["data"] if item["title"] == "Welcome to Bazaar AI")

    marked = client.post(f"/api/notifications/{welcome['id']}/read", headers=headers)
    assert marked.status_code == 200
    assert marked.json()["is_read"] is True

    not_found = client.post("/api/notifications/99999999/read", headers=headers)
    assert not_found.status_code == 404

    mark_all = client.post("/api/notifications/read-all", headers=headers)
    assert mark_all.status_code == 200
    assert client.get("/api/notifications/unread-count", headers=headers).json()["unread"] == 0

    admin_list = client.get(
        "/api/admin/notifications",
        params={"user_id": user["id"]},
        headers=admin_headers,
    )
    assert admin_list.status_code == 200
    assert all(item["user_id"] == user["id"] for item in admin_list.json()["data"])

    db.expire_all()
    assert db.query(Notification).filter(Notification.user_id == user["id"]).count() >= 1


def test_customer_profile_and_address_crud(client, db):
    headers, _ = register_user(client, "profile")
    other_headers, _ = register_user(client, "addressintruder")

    profile = client.get("/api/customers/me", headers=headers)
    assert profile.status_code == 200

    updated_profile = client.put(
        "/api/customers/me",
        headers=headers,
        json={"full_name": "Updated Profile Name", "phone": "+91 90000 33333"},
    )
    assert updated_profile.status_code == 200
    assert updated_profile.json()["full_name"] == "Updated Profile Name"

    first = client.post("/api/customers/addresses", headers=headers, json=ADDRESS_PAYLOAD)
    assert first.status_code == 201
    first_address = first.json()
    assert first_address["is_default"] is True

    second_payload = dict(ADDRESS_PAYLOAD)
    second_payload.update({"label": "work", "line1": "99 Office Road", "is_default": True})
    second = client.post("/api/customers/addresses", headers=headers, json=second_payload)
    assert second.status_code == 201
    second_address = second.json()

    listing = client.get("/api/customers/addresses", headers=headers).json()
    assert len(listing) == 2
    assert [item["id"] for item in listing if item["is_default"]] == [second_address["id"]]

    forbidden = client.get(
        f"/api/customers/addresses/{first_address['id']}", headers=other_headers
    )
    assert forbidden.status_code == 404

    detail = client.get(f"/api/customers/addresses/{first_address['id']}", headers=headers)
    assert detail.status_code == 200

    patched = client.put(
        f"/api/customers/addresses/{first_address['id']}",
        headers=headers,
        json={"line1": "21 Updated Street"},
    )
    assert patched.status_code == 200
    assert patched.json()["line1"] == "21 Updated Street"

    made_default = client.put(
        f"/api/customers/addresses/{first_address['id']}/default", headers=headers
    )
    assert made_default.status_code == 200
    db.expire_all()
    assert db.query(Address).filter(Address.id == first_address["id"]).one().is_default is True
    assert db.query(Address).filter(Address.id == second_address["id"]).one().is_default is False

    deleted = client.delete(
        f"/api/customers/addresses/{first_address['id']}", headers=headers
    )
    assert deleted.status_code == 200
    db.expire_all()
    assert db.query(Address).filter(Address.id == second_address["id"]).one().is_default is True


def test_admin_user_management_and_overview(client, db):
    admin_headers, admin = make_admin(client)

    roles = client.get("/api/admin/roles", headers=admin_headers)
    assert roles.status_code == 200
    assert {role["name"] for role in roles.json()} == {"customer", "shopkeeper", "admin"}

    overview = client.get("/api/admin/overview", headers=admin_headers)
    assert overview.status_code == 200
    assert overview.json()["total_users"] >= 1
    assert overview.json()["total_shops"] >= 0

    email = unique_email("admincreated")
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={
            "email": email,
            "full_name": "Admin Created Shopkeeper",
            "password": TEST_PASSWORD,
            "role": "shopkeeper",
            "phone": "+91 90000 44444",
        },
    )
    assert created.status_code == 201, created.text
    created_user = created.json()

    db.expire_all()
    db_user = db.query(User).filter(User.email == email).one()
    assert db_user.hashed_password != TEST_PASSWORD
    assert verify_password(TEST_PASSWORD, db_user.hashed_password)
    assert db_user.role_id is not None

    duplicate = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={"email": email.upper(), "full_name": "Duplicate", "password": TEST_PASSWORD},
    )
    assert duplicate.status_code == 409

    filtered = client.get(
        "/api/admin/users",
        params={"role": "shopkeeper", "search": "admincreated", "page_size": 5},
        headers=admin_headers,
    )
    assert filtered.status_code == 200
    assert filtered.json()["meta"]["total"] >= 1
    assert all(item["role"] == "shopkeeper" for item in filtered.json()["data"])

    changed = client.put(
        f"/api/admin/users/{created_user['id']}",
        headers=admin_headers,
        json={"role": "customer", "is_active": False, "full_name": "Suspended User"},
    )
    assert changed.status_code == 200
    assert changed.json()["role"] == "customer"
    assert changed.json()["is_active"] is False

    suspended_login = client.post(
        "/api/auth/login", json={"email": email, "password": TEST_PASSWORD}
    )
    assert suspended_login.status_code == 403

    self_deactivate = client.put(
        f"/api/admin/users/{admin['id']}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert self_deactivate.status_code == 400

    categories = client.get("/api/admin/categories", headers=admin_headers)
    assert categories.status_code == 200
    assert len(categories.json()["data"]) >= 8

    non_admin = register_user(client, "adminintruder")[0]
    denied = client.get("/api/admin/overview", headers=non_admin)
    assert denied.status_code == 403
