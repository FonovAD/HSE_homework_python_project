from app.models.enums import UserRole


async def test_list_categories_with_product_counts(client, catalog):
    response = await client.get("/api/v1/categories")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 2
    counts = {item["name"]: item["products_count"] for item in data["items"]}
    assert counts == {"Books": 2, "Electronics": 3}


async def test_search_categories(client, catalog):
    response = await client.get("/api/v1/categories", params={"search": "book"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["name"] == "Books"


async def test_get_category(client, catalog):
    category_id = catalog["categories"]["electronics"]
    response = await client.get(f"/api/v1/categories/{category_id}")
    assert response.status_code == 200
    assert response.json()["name"] == "Electronics"

    missing = await client.get("/api/v1/categories/9999")
    assert missing.status_code == 404


async def test_create_category_as_admin(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    response = await client.post(
        "/api/v1/categories",
        json={"name": "  Garden   tools ", "description": "Tools for garden"},
        headers=headers,
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Garden tools"


async def test_create_category_duplicate(client, auth_headers, catalog):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    response = await client.post("/api/v1/categories", json={"name": "electronics"}, headers=headers)
    assert response.status_code == 409


async def test_create_category_forbidden_for_user(client, auth_headers):
    headers = await auth_headers(login="alice")
    response = await client.post("/api/v1/categories", json={"name": "Garden tools"}, headers=headers)
    assert response.status_code == 403


async def test_create_category_requires_auth(client):
    response = await client.post("/api/v1/categories", json={"name": "Garden tools"})
    assert response.status_code == 401


async def test_create_category_validation(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    response = await client.post("/api/v1/categories", json={"name": ""}, headers=headers)
    assert response.status_code == 422


async def test_update_category(client, auth_headers, catalog):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    category_id = catalog["categories"]["books"]
    response = await client.patch(
        f"/api/v1/categories/{category_id}",
        json={"name": "Literature", "description": "Books and magazines"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Literature"
    assert response.json()["description"] == "Books and magazines"


async def test_update_category_to_existing_name(client, auth_headers, catalog):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    category_id = catalog["categories"]["books"]
    response = await client.patch(f"/api/v1/categories/{category_id}", json={"name": "Electronics"}, headers=headers)
    assert response.status_code == 409


async def test_delete_empty_category(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    created = await client.post("/api/v1/categories", json={"name": "Garden tools"}, headers=headers)
    category_id = created.json()["id"]
    response = await client.delete(f"/api/v1/categories/{category_id}", headers=headers)
    assert response.status_code == 204
    assert (await client.get(f"/api/v1/categories/{category_id}")).status_code == 404


async def test_delete_category_with_products(client, auth_headers, catalog):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    category_id = catalog["categories"]["electronics"]
    response = await client.delete(f"/api/v1/categories/{category_id}", headers=headers)
    assert response.status_code == 409


async def test_delete_category_forbidden_for_user(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    category_id = catalog["categories"]["electronics"]
    response = await client.delete(f"/api/v1/categories/{category_id}", headers=headers)
    assert response.status_code == 403
