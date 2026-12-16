from app.models.enums import UserRole

REGISTER_DATA = {
    "first_name": "Ivan",
    "last_name": "Petrov",
    "login": "ivan",
    "email": "ivan@example.com",
    "password": "strong-password",
}


async def test_register_login_and_profile(client):
    register = await client.post("/api/v1/auth/register", json=REGISTER_DATA)
    assert register.status_code == 201
    body = register.json()
    assert body["login"] == "ivan"
    assert body["role"] == UserRole.USER.value
    assert "hashed_password" not in body

    login = await client.post("/api/v1/auth/login", json={"login": "ivan", "password": "strong-password"})
    assert login.status_code == 200
    tokens = login.json()
    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] > 0

    profile = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert profile.status_code == 200
    assert profile.json()["email"] == "ivan@example.com"


async def test_register_duplicate_login(client, make_user):
    await make_user(login="ivan")
    register = await client.post("/api/v1/auth/register", json=REGISTER_DATA)
    assert register.status_code == 409


async def test_register_duplicate_email(client, make_user):
    await make_user(login="other", email="ivan@example.com")
    register = await client.post("/api/v1/auth/register", json=REGISTER_DATA)
    assert register.status_code == 409


async def test_register_rejects_short_password(client):
    data = {**REGISTER_DATA, "password": "short"}
    response = await client.post("/api/v1/auth/register", json=data)
    assert response.status_code == 422


async def test_register_rejects_invalid_login(client):
    data = {**REGISTER_DATA, "login": "bad login!"}
    response = await client.post("/api/v1/auth/register", json=data)
    assert response.status_code == 422


async def test_login_with_wrong_password(client, make_user):
    await make_user(login="ivan")
    response = await client.post("/api/v1/auth/login", json={"login": "ivan", "password": "wrong-password"})
    assert response.status_code == 401


async def test_login_unknown_user(client):
    response = await client.post("/api/v1/auth/login", json={"login": "ghost", "password": "password123"})
    assert response.status_code == 401


async def test_login_blocked_user(client, make_user):
    await make_user(login="blocked", is_active=False)
    response = await client.post("/api/v1/auth/login", json={"login": "blocked", "password": "password123"})
    assert response.status_code == 403


async def test_me_requires_token(client):
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401


async def test_me_rejects_invalid_token(client):
    response = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid-token"})
    assert response.status_code == 401


async def test_refresh_rotates_tokens(client, make_user):
    await make_user(login="ivan")
    login = await client.post("/api/v1/auth/login", json={"login": "ivan", "password": "password123"})
    tokens = login.json()

    refreshed = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()
    assert new_tokens["refresh_token"] != tokens["refresh_token"]

    reused = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert reused.status_code == 401

    valid = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_tokens['access_token']}"})
    assert valid.status_code == 200


async def test_refresh_with_access_token_fails(client, make_user):
    await make_user(login="ivan")
    login = await client.post("/api/v1/auth/login", json={"login": "ivan", "password": "password123"})
    tokens = login.json()
    response = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert response.status_code == 401


async def test_logout_revokes_refresh_token(client, make_user):
    await make_user(login="ivan")
    login = await client.post("/api/v1/auth/login", json={"login": "ivan", "password": "password123"})
    tokens = login.json()

    logout = await client.post("/api/v1/auth/logout", json={"refresh_token": tokens["refresh_token"]})
    assert logout.status_code == 204

    refreshed = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 401


async def test_change_password(client, make_user):
    await make_user(login="ivan", password="password123")
    headers = await _login_headers(client, "ivan", "password123")

    wrong = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "wrong-password", "new_password": "new-password-1"},
        headers=headers,
    )
    assert wrong.status_code == 400

    same = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "password123", "new_password": "password123"},
        headers=headers,
    )
    assert same.status_code == 400

    changed = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "password123", "new_password": "new-password-1"},
        headers=headers,
    )
    assert changed.status_code == 204

    old_login = await client.post("/api/v1/auth/login", json={"login": "ivan", "password": "password123"})
    assert old_login.status_code == 401

    new_login = await client.post("/api/v1/auth/login", json={"login": "ivan", "password": "new-password-1"})
    assert new_login.status_code == 200


async def test_oauth2_token_endpoint(client, make_user):
    await make_user(login="ivan")
    response = await client.post("/api/v1/auth/token", data={"username": "ivan", "password": "password123"})
    assert response.status_code == 200
    assert "access_token" in response.json()


async def _login_headers(client, login, password):
    response = await client.post("/api/v1/auth/login", json={"login": login, "password": password})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
