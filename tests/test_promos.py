from app.models.enums import UserRole

PROMO_PAYLOAD = {
    "title": "Autumn sale",
    "description": "Discount on all electronics",
    "discount_percent": 15,
    "is_active": True,
}


async def test_public_promo_list(client, auth_headers):
    admin_headers = await auth_headers(login="root", role=UserRole.ADMIN)
    await client.post("/api/v1/promos", json=PROMO_PAYLOAD, headers=admin_headers)
    await client.post(
        "/api/v1/promos", json={**PROMO_PAYLOAD, "title": "Hidden", "is_active": False}, headers=admin_headers
    )

    response = await client.get("/api/v1/promos")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["title"] == "Autumn sale"


async def test_admin_can_see_inactive_promos(client, auth_headers):
    admin_headers = await auth_headers(login="root", role=UserRole.ADMIN)
    await client.post("/api/v1/promos", json={**PROMO_PAYLOAD, "is_active": False}, headers=admin_headers)

    response = await client.get("/api/v1/promos", params={"include_inactive": True}, headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["total"] == 1


async def test_inactive_promos_forbidden_for_user(client, auth_headers):
    headers = await auth_headers(login="alice")
    response = await client.get("/api/v1/promos", params={"include_inactive": True}, headers=headers)
    assert response.status_code == 403

    anonymous = await client.get("/api/v1/promos", params={"include_inactive": True})
    assert anonymous.status_code == 403


async def test_create_promo(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    response = await client.post("/api/v1/promos", json=PROMO_PAYLOAD, headers=headers)
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Autumn sale"
    assert body["discount_percent"] == 15


async def test_create_promo_validation(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    response = await client.post("/api/v1/promos", json={**PROMO_PAYLOAD, "discount_percent": 101}, headers=headers)
    assert response.status_code == 422

    bad_period = await client.post(
        "/api/v1/promos",
        json={**PROMO_PAYLOAD, "starts_at": "2026-12-10T10:00:00Z", "ends_at": "2026-12-01T10:00:00Z"},
        headers=headers,
    )
    assert bad_period.status_code == 422


async def test_create_promo_forbidden_for_user(client, auth_headers):
    headers = await auth_headers(login="alice")
    response = await client.post("/api/v1/promos", json=PROMO_PAYLOAD, headers=headers)
    assert response.status_code == 403


async def test_get_promo(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    created = await client.post("/api/v1/promos", json=PROMO_PAYLOAD, headers=headers)
    promo_id = created.json()["id"]

    response = await client.get(f"/api/v1/promos/{promo_id}")
    assert response.status_code == 200
    assert response.json()["id"] == promo_id

    missing = await client.get("/api/v1/promos/9999")
    assert missing.status_code == 404


async def test_update_promo(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    created = await client.post("/api/v1/promos", json=PROMO_PAYLOAD, headers=headers)
    promo_id = created.json()["id"]

    response = await client.patch(
        f"/api/v1/promos/{promo_id}",
        json={"title": "Winter sale", "discount_percent": 25, "is_active": False},
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Winter sale"
    assert body["discount_percent"] == 25
    assert body["is_active"] is False


async def test_delete_promo(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    created = await client.post("/api/v1/promos", json=PROMO_PAYLOAD, headers=headers)
    promo_id = created.json()["id"]

    response = await client.delete(f"/api/v1/promos/{promo_id}", headers=headers)
    assert response.status_code == 204
    assert (await client.get(f"/api/v1/promos/{promo_id}")).status_code == 404


async def test_active_promo_cache_is_invalidated(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    await client.post("/api/v1/promos", json=PROMO_PAYLOAD, headers=headers)

    first = await client.get("/api/v1/promos")
    assert first.json()["total"] == 1

    await client.post("/api/v1/promos", json={**PROMO_PAYLOAD, "title": "Second sale"}, headers=headers)

    second = await client.get("/api/v1/promos")
    assert second.json()["total"] == 2


async def test_promo_period_filters_active_items(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    await client.post(
        "/api/v1/promos",
        json={
            **PROMO_PAYLOAD,
            "title": "Expired",
            "starts_at": "2020-01-01T00:00:00Z",
            "ends_at": "2020-02-01T00:00:00Z",
        },
        headers=headers,
    )
    await client.post(
        "/api/v1/promos",
        json={**PROMO_PAYLOAD, "title": "Future", "starts_at": "2099-01-01T00:00:00Z"},
        headers=headers,
    )
    await client.post("/api/v1/promos", json={**PROMO_PAYLOAD, "title": "Current"}, headers=headers)

    response = await client.get("/api/v1/promos")
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["title"] == "Current"
