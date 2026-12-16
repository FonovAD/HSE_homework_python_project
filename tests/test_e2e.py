from app.models.enums import UserRole


async def test_full_shop_journey(client, auth_headers):
    admin_headers = await auth_headers(login="root", role=UserRole.ADMIN)

    category = await client.post(
        "/api/v1/categories",
        json={"name": "E2E Electronics", "description": "Category created during the end-to-end scenario"},
        headers=admin_headers,
    )
    assert category.status_code == 201
    category_id = category.json()["id"]

    product = await client.post(
        "/api/v1/products",
        json={
            "name": "E2E Phone",
            "description": "Phone created during the end-to-end scenario",
            "price": 10000.0,
            "category_id": category_id,
            "stock": 5,
        },
        headers=admin_headers,
    )
    assert product.status_code == 201
    product_id = product.json()["id"]

    registration = await client.post(
        "/api/v1/auth/register",
        json={
            "first_name": "Elena",
            "last_name": "Sidorova",
            "login": "elena",
            "email": "elena@example.com",
            "password": "elena-password",
        },
    )
    assert registration.status_code == 201

    login = await client.post("/api/v1/auth/login", json={"login": "elena", "password": "elena-password"})
    assert login.status_code == 200
    tokens = login.json()
    user_headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    catalog = await client.get(
        "/api/v1/products",
        params={"category_id": category_id, "search": "phone", "in_stock": True},
    )
    assert catalog.status_code == 200
    assert catalog.json()["total"] == 1

    details = await client.get(f"/api/v1/products/{product_id}", headers=user_headers)
    assert details.status_code == 200
    assert details.json()["category"]["name"] == "E2E Electronics"

    history = await client.get("/api/v1/me/history", headers=user_headers)
    assert history.json()["total"] == 1

    added = await client.post(
        "/api/v1/cart/items",
        json={"product_id": product_id, "quantity": 2},
        headers=user_headers,
    )
    assert added.status_code == 201

    cart = await client.get("/api/v1/cart", headers=user_headers)
    assert cart.json()["total_quantity"] == 2
    assert cart.json()["total_price"] == 20000.0

    order = await client.post(
        "/api/v1/orders",
        json={
            "full_name": "Elena Sidorova",
            "phone": "+7 900 555-44-33",
            "address": "Saint Petersburg, Nevsky prospect, 10",
            "comment": "Deliver in the evening",
        },
        headers=user_headers,
    )
    assert order.status_code == 201
    order_id = order.json()["id"]
    assert order.json()["status"] == "created"
    assert order.json()["total"] == 20000.0

    empty_cart = await client.get("/api/v1/cart", headers=user_headers)
    assert empty_cart.json()["total"] == 0

    reduced_product = await client.get(f"/api/v1/products/{product_id}")
    assert reduced_product.json()["stock"] == 3

    review = await client.post(
        f"/api/v1/products/{product_id}/reviews",
        json={"rating": 5, "text": "Fast delivery and great quality"},
        headers=user_headers,
    )
    assert review.status_code == 201

    rated_product = await client.get(f"/api/v1/products/{product_id}")
    assert rated_product.json()["rating"] == 5.0
    assert rated_product.json()["rating_count"] == 1

    recommendations = await client.get("/api/v1/recommendations", headers=user_headers)
    assert recommendations.status_code == 200
    assert all(item["id"] != product_id for item in recommendations.json())

    admin_orders = await client.get("/api/v1/orders/admin/all", headers=admin_headers)
    assert admin_orders.json()["total"] == 1

    paid = await client.patch(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "paid"},
        headers=admin_headers,
    )
    assert paid.status_code == 200
    shipped = await client.patch(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "shipped"},
        headers=admin_headers,
    )
    assert shipped.json()["status"] == "shipped"

    user_order = await client.get(f"/api/v1/orders/{order_id}", headers=user_headers)
    assert user_order.json()["status"] == "shipped"

    promo = await client.post(
        "/api/v1/promos",
        json={"title": "E2E promo", "description": "Promo created during the scenario", "discount_percent": 5},
        headers=admin_headers,
    )
    assert promo.status_code == 201

    public_promos = await client.get("/api/v1/promos")
    assert any(item["title"] == "E2E promo" for item in public_promos.json()["items"])

    refreshed = await client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refreshed.status_code == 200
    renewed_headers = {"Authorization": f"Bearer {refreshed.json()['access_token']}"}
    assert (await client.get("/api/v1/auth/me", headers=renewed_headers)).status_code == 200
