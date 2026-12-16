from app.models.enums import UserRole


async def test_list_products_pagination(client, catalog):
    response = await client.get("/api/v1/products")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 5
    assert data["page"] == 1
    assert data["size"] == 20
    assert data["pages"] == 1

    paginated = await client.get("/api/v1/products", params={"page": 2, "size": 2})
    assert paginated.status_code == 200
    assert len(paginated.json()["items"]) == 2
    assert paginated.json()["pages"] == 3


async def test_filter_products_by_category(client, catalog):
    category_id = catalog["categories"]["electronics"]
    response = await client.get("/api/v1/products", params={"category_id": category_id})
    assert response.status_code == 200
    assert response.json()["total"] == 3


async def test_filter_products_by_price_range(client, catalog):
    response = await client.get("/api/v1/products", params={"min_price": 600, "max_price": 2000})
    assert response.status_code == 200
    prices = sorted(item["price"] for item in response.json()["items"])
    assert prices == [800.0, 1000.0, 1500.0]


async def test_filter_products_by_rating(client, catalog):
    response = await client.get("/api/v1/products", params={"min_rating": 4.5})
    assert response.status_code == 200
    names = {item["name"] for item in response.json()["items"]}
    assert names == {"Nova Phone", "Air Laptop", "Python Book"}


async def test_search_products_by_name_and_description(client, catalog):
    by_name = await client.get("/api/v1/products", params={"search": "laptop"})
    assert by_name.json()["total"] == 1

    by_description = await client.get("/api/v1/products", params={"search": "guide"})
    assert by_description.json()["total"] == 2


async def test_filter_products_by_stock(client, catalog):
    in_stock = await client.get("/api/v1/products", params={"in_stock": True})
    assert in_stock.json()["total"] == 4

    out_of_stock = await client.get("/api/v1/products", params={"in_stock": False})
    assert out_of_stock.json()["total"] == 1
    assert out_of_stock.json()["items"][0]["name"] == "Algo Book"


async def test_sort_products(client, catalog):
    ascending = await client.get("/api/v1/products", params={"sort_by": "price", "sort_order": "asc"})
    prices = [item["price"] for item in ascending.json()["items"]]
    assert prices == sorted(prices)

    descending = await client.get("/api/v1/products", params={"sort_by": "rating", "sort_order": "desc"})
    ratings = [item["rating"] for item in descending.json()["items"]]
    assert ratings == sorted(ratings, reverse=True)


async def test_sort_products_validation(client):
    response = await client.get("/api/v1/products", params={"sort_by": "unknown"})
    assert response.status_code == 422


async def test_get_product(client, catalog):
    product_id = catalog["phone_id"]
    response = await client.get(f"/api/v1/products/{product_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Nova Phone"
    assert body["category"]["name"] == "Electronics"

    missing = await client.get("/api/v1/products/9999")
    assert missing.status_code == 404


async def test_create_product_as_admin(client, auth_headers, catalog):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    payload = {
        "name": "Smart Watch",
        "description": "Fitness watch",
        "price": 7990.0,
        "category_id": catalog["categories"]["electronics"],
        "stock": 7,
        "image_url": "https://example.com/watch.png",
    }
    response = await client.post("/api/v1/products", json=payload, headers=headers)
    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Smart Watch"
    assert body["rating"] == 0.0
    assert body["rating_count"] == 0
    assert body["category"]["id"] == catalog["categories"]["electronics"]


async def test_create_product_with_unknown_category(client, auth_headers):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    response = await client.post(
        "/api/v1/products",
        json={"name": "Ghost", "price": 10.0, "category_id": 9999},
        headers=headers,
    )
    assert response.status_code == 404


async def test_create_product_validation(client, auth_headers, catalog):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    response = await client.post(
        "/api/v1/products",
        json={"name": "Bad price", "price": 0, "category_id": catalog["categories"]["books"]},
        headers=headers,
    )
    assert response.status_code == 422


async def test_create_product_forbidden_for_user(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    response = await client.post(
        "/api/v1/products",
        json={"name": "Phone", "price": 100.0, "category_id": catalog["categories"]["books"]},
        headers=headers,
    )
    assert response.status_code == 403


async def test_update_product(client, auth_headers, catalog):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    product_id = catalog["phone_id"]
    response = await client.patch(
        f"/api/v1/products/{product_id}",
        json={"price": 1200.0, "stock": 1, "description": "Updated description"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["price"] == 1200.0
    assert response.json()["stock"] == 1

    missing = await client.patch("/api/v1/products/9999", json={"price": 1.0}, headers=headers)
    assert missing.status_code == 404


async def test_update_product_forbidden_for_user(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    response = await client.patch(f"/api/v1/products/{catalog['phone_id']}", json={"price": 1.0}, headers=headers)
    assert response.status_code == 403


async def test_delete_product(client, auth_headers, catalog):
    headers = await auth_headers(login="root", role=UserRole.ADMIN)
    product_id = catalog["phone_id"]
    response = await client.delete(f"/api/v1/products/{product_id}", headers=headers)
    assert response.status_code == 204
    assert (await client.get(f"/api/v1/products/{product_id}")).status_code == 404


async def test_delete_product_with_related_data(client, auth_headers, catalog):
    user_headers = await auth_headers(login="alice")
    admin_headers = await auth_headers(login="root", role=UserRole.ADMIN)
    product_id = catalog["phone_id"]

    await client.post(
        f"/api/v1/products/{product_id}/reviews", json={"rating": 5, "text": "Great"}, headers=user_headers
    )
    await client.post("/api/v1/cart/items", json={"product_id": product_id, "quantity": 1}, headers=user_headers)
    await client.get(f"/api/v1/products/{product_id}", headers=user_headers)

    response = await client.delete(f"/api/v1/products/{product_id}", headers=admin_headers)
    assert response.status_code == 204
    history = await client.get("/api/v1/me/history", headers=user_headers)
    assert history.json()["total"] == 0
    cart = await client.get("/api/v1/cart", headers=user_headers)
    assert cart.json()["total"] == 0


async def test_delete_product_forbidden_for_user(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    response = await client.delete(f"/api/v1/products/{catalog['phone_id']}", headers=headers)
    assert response.status_code == 403
