from app.models.enums import UserRole


async def test_list_users_as_admin(client, auth_headers, make_user):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    await make_user(login="alice", email="alice@example.com")
    response = await client.get("/api/v1/users", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    assert {item["login"] for item in data["items"]} == {"root", "alice"}


async def test_list_users_forbidden_for_regular_user(client, auth_headers):
    headers = await auth_headers(login="alice")
    response = await client.get("/api/v1/users", headers=headers)
    assert response.status_code == 403


async def test_list_users_requires_auth(client):
    response = await client.get("/api/v1/users")
    assert response.status_code == 401


async def test_users_filters_and_pagination(client, auth_headers, make_user):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    await make_user(login="alice", email="alice@example.com")
    await make_user(login="bob", email="bob@example.com")
    await make_user(login="charlie", email="charlie@example.com", role=UserRole.ADMIN)

    by_search = await client.get("/api/v1/users", params={"search": "ali"}, headers=headers)
    assert by_search.json()["total"] == 1
    assert by_search.json()["items"][0]["login"] == "alice"

    by_role = await client.get("/api/v1/users", params={"role": "admin"}, headers=headers)
    assert by_role.json()["total"] == 2

    paginated = await client.get("/api/v1/users", params={"page": 1, "size": 2}, headers=headers)
    assert len(paginated.json()["items"]) == 2
    assert paginated.json()["pages"] == 2


async def test_get_user(client, auth_headers, make_user):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    alice = await make_user(login="alice")
    response = await client.get(f"/api/v1/users/{alice.id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["login"] == "alice"

    missing = await client.get("/api/v1/users/9999", headers=headers)
    assert missing.status_code == 404


async def test_update_user(client, auth_headers, make_user):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    alice = await make_user(login="alice")
    response = await client.patch(
        f"/api/v1/users/{alice.id}",
        json={"first_name": "Alice", "last_name": "Cooper", "email": "alice.cooper@example.com"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["last_name"] == "Cooper"
    assert response.json()["email"] == "alice.cooper@example.com"


async def test_update_user_rejects_duplicate_email(client, auth_headers, make_user):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    alice = await make_user(login="alice", email="alice@example.com")
    await make_user(login="bob", email="bob@example.com")
    response = await client.patch(f"/api/v1/users/{alice.id}", json={"email": "bob@example.com"}, headers=headers)
    assert response.status_code == 409


async def test_blocked_user_loses_access(client, auth_headers, make_user):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    alice = await make_user(login="alice")
    login = await client.post("/api/v1/auth/login", json={"login": "alice", "password": "password123"})
    alice_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    blocked = await client.patch(f"/api/v1/users/{alice.id}", json={"is_active": False}, headers=headers)
    assert blocked.status_code == 200

    response = await client.get("/api/v1/auth/me", headers=alice_headers)
    assert response.status_code == 401


async def test_change_user_role(client, auth_headers, make_user):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    alice = await make_user(login="alice")
    response = await client.patch(f"/api/v1/users/{alice.id}/role", json={"role": "admin"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["role"] == UserRole.ADMIN.value


async def test_admin_cannot_change_own_role(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    me = await client.get("/api/v1/auth/me", headers=headers)
    response = await client.patch(f"/api/v1/users/{me.json()['id']}/role", json={"role": "user"}, headers=headers)
    assert response.status_code == 400


async def test_role_update_forbidden_for_user(client, auth_headers, make_user):
    headers = await auth_headers(login="alice")
    bob = await make_user(login="bob")
    response = await client.patch(f"/api/v1/users/{bob.id}/role", json={"role": "admin"}, headers=headers)
    assert response.status_code == 403


async def test_invalid_role_is_rejected(client, auth_headers, make_user):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    alice = await make_user(login="alice")
    response = await client.patch(f"/api/v1/users/{alice.id}/role", json={"role": "superuser"}, headers=headers)
    assert response.status_code == 422
