"""Authentication, authorization and API-contract integration tests."""

from app.core.security import verify_password
from app.models.models import User
from tests.conftest import TEST_PASSWORD, auth_headers, login, register_user, unique_email


def test_health_and_openapi_contract(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert health.json()["version"] == "2.0.0"

    schema_response = client.get("/openapi.json")
    assert schema_response.status_code == 200
    schema = schema_response.json()
    assert schema["info"]["title"] == "Bazaar AI"

    expected_paths = {
        "/api/auth/register",
        "/api/auth/login",
        "/api/auth/me",
        "/api/roles" if "/api/roles" in schema["paths"] else "/api/admin/roles",
        "/api/shops" if "/api/shops" in schema["paths"] else "/api/stores",
        "/api/products",
        "/api/cart",
        "/api/cart/checkout",
        "/api/orders/{order_id}/track",
        "/api/customers/addresses",
        "/api/notifications",
        "/api/reviews",
        "/api/admin/users",
    }
    assert expected_paths.issubset(set(schema["paths"]))

    operation_ids = [
        operation.get("operationId")
        for methods in schema["paths"].values()
        for operation in methods.values()
        if isinstance(operation, dict) and operation.get("operationId")
    ]
    assert operation_ids
    assert len(operation_ids) == len(set(operation_ids))


def test_registration_hashes_password_and_links_role(client, db):
    headers, user = register_user(client, "customer", role="customer")

    assert user["role"] == "customer"
    assert user["is_active"] is True

    db_user = db.query(User).filter(User.email == user["email"]).one()
    assert db_user.hashed_password != TEST_PASSWORD
    assert db_user.hashed_password.startswith("$2b$")
    assert verify_password(TEST_PASSWORD, db_user.hashed_password)
    assert db_user.role_id is not None

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["id"] == user["id"]


def test_login_is_case_insensitive_and_rejects_bad_password(client):
    headers, user = register_user(client, "login")
    _headers, logged_in = login(client, user["email"].upper())
    assert logged_in["id"] == user["id"]

    bad = client.post(
        "/api/auth/login",
        json={"email": user["email"], "password": "WrongPassword123"},
    )
    assert bad.status_code == 401
    body = bad.json()
    assert body["success"] is False
    assert body["error"]["code"] == 401


def test_public_registration_cannot_create_admin(client):
    response = client.post(
        "/api/auth/register",
        json={
            "email": unique_email("escalation"),
            "full_name": "Role Escalation Attempt",
            "password": TEST_PASSWORD,
            "role": "admin",
        },
    )
    assert response.status_code == 403
    assert "cannot be created" in response.json()["detail"]


def test_duplicate_registration_and_validation_errors(client):
    headers, user = register_user(client, "duplicate")
    assert headers["Authorization"].startswith("Bearer ")

    duplicate = client.post(
        "/api/auth/register",
        json={
            "email": user["email"].upper(),
            "full_name": "Duplicate User",
            "password": TEST_PASSWORD,
        },
    )
    assert duplicate.status_code == 409

    invalid = client.post(
        "/api/auth/register",
        json={
            "email": "not-an-email",
            "full_name": "X",
            "password": "short",
        },
    )
    assert invalid.status_code == 422
    body = invalid.json()
    assert body["success"] is False
    assert body["error"]["code"] == 422
    assert isinstance(body["detail"], list)
    assert body["detail"]


def test_authentication_and_role_dependencies(client):
    unauthenticated = client.get("/api/cart")
    assert unauthenticated.status_code == 401

    customer_headers, _ = register_user(client, "customerrole", role="customer")
    forbidden = client.post(
        "/api/products",
        headers=customer_headers,
        json={"name": "Forbidden", "price": 10, "stock_quantity": 1},
    )
    assert forbidden.status_code == 403

    invalid_token = client.get("/api/customers/me", headers=auth_headers("invalid.token.value"))
    assert invalid_token.status_code == 401


def test_not_found_uses_standard_error_envelope(client):
    response = client.get("/api/products/99999999")
    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"] == {"code": 404, "message": "Product not found"}
