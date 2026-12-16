async def test_view_history_is_recorded(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    await client.get(f"/api/v1/products/{catalog['phone_id']}", headers=headers)
    await client.get(f"/api/v1/products/{catalog['laptop_id']}", headers=headers)
    await client.get(f"/api/v1/products/{catalog['phone_id']}", headers=headers)

    response = await client.get("/api/v1/me/history", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    first = body["items"][0]
    assert first["product"]["id"] == catalog["phone_id"]
    assert first["view_count"] == 2
    assert body["items"][1]["view_count"] == 1


async def test_anonymous_views_are_not_recorded(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    await client.get(f"/api/v1/products/{catalog['phone_id']}")
    response = await client.get("/api/v1/me/history", headers=headers)
    assert response.json()["total"] == 0


async def test_history_pagination(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    for product_id in (catalog["phone_id"], catalog["laptop_id"], catalog["tablet_id"]):
        await client.get(f"/api/v1/products/{product_id}", headers=headers)

    response = await client.get("/api/v1/me/history", params={"page": 2, "size": 2}, headers=headers)
    assert response.status_code == 200
    assert response.json()["pages"] == 2
    assert len(response.json()["items"]) == 1


async def test_clear_history(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    await client.get(f"/api/v1/products/{catalog['phone_id']}", headers=headers)
    response = await client.delete("/api/v1/me/history", headers=headers)
    assert response.status_code == 204
    assert (await client.get("/api/v1/me/history", headers=headers)).json()["total"] == 0


async def test_history_requires_auth(client):
    assert (await client.get("/api/v1/me/history")).status_code == 401
    assert (await client.delete("/api/v1/me/history")).status_code == 401


async def test_recommendations_are_based_on_history(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    await client.get(f"/api/v1/products/{catalog['phone_id']}", headers=headers)

    response = await client.get("/api/v1/recommendations", params={"limit": 5}, headers=headers)
    assert response.status_code == 200
    items = response.json()
    assert items
    assert all(item["id"] != catalog["phone_id"] for item in items)
    assert any(item["id"] in (catalog["laptop_id"], catalog["tablet_id"]) for item in items)
    assert all(item["reason"] for item in items)


async def test_recommendations_without_history_return_popular(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    response = await client.get("/api/v1/recommendations", headers=headers)
    assert response.status_code == 200
    items = response.json()
    assert items
    assert len(items) <= 10
    assert all(item["id"] != catalog["algo_book_id"] for item in items)
    assert items[0]["rating"] >= items[-1]["rating"]


async def test_recommendations_limit_validation(client, auth_headers):
    headers = await auth_headers(login="alice")
    assert (await client.get("/api/v1/recommendations", params={"limit": 0}, headers=headers)).status_code == 422
    assert (await client.get("/api/v1/recommendations", params={"limit": 51}, headers=headers)).status_code == 422


async def test_recommendations_require_auth(client):
    assert (await client.get("/api/v1/recommendations")).status_code == 401
