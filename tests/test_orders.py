from app.models.enums import UserRole


async def _fill_cart(client, headers, items):
    for product_id, quantity in items:
        response = await client.post(
            "/api/v1/cart/items",
            json={"product_id": product_id, "quantity": quantity},
            headers=headers,
        )
        assert response.status_code == 201, response.text


async def test_checkout_creates_order(client, auth_headers, catalog, order_payload):
    headers = await auth_headers(login="alice")
    await _fill_cart(client, headers, [(catalog["phone_id"], 2), (catalog["python_book_id"], 1)])

    response = await client.post("/api/v1/orders", json=order_payload, headers=headers)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "created"
    assert body["total"] == 2500.0
    assert len(body["items"]) == 2
    assert body["full_name"] == order_payload["full_name"]

    cart = await client.get("/api/v1/cart", headers=headers)
    assert cart.json()["total"] == 0

    phone = await client.get(f"/api/v1/products/{catalog['phone_id']}")
    assert phone.json()["stock"] == 3

    book = await client.get(f"/api/v1/products/{catalog['python_book_id']}")
    assert book.json()["stock"] == 9


async def test_checkout_with_empty_cart(client, auth_headers, order_payload):
    headers = await auth_headers(login="alice")
    response = await client.post("/api/v1/orders", json=order_payload, headers=headers)
    assert response.status_code == 400


async def test_checkout_with_insufficient_stock(client, auth_headers, catalog, order_payload):
    admin_headers = await auth_headers(login="root", role=UserRole.ADMIN)
    headers = await auth_headers(login="alice")
    await _fill_cart(client, headers, [(catalog["phone_id"], 2)])

    await client.patch(f"/api/v1/products/{catalog['phone_id']}", json={"stock": 1}, headers=admin_headers)

    response = await client.post("/api/v1/orders", json=order_payload, headers=headers)
    assert response.status_code == 409


async def test_checkout_validation(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    await _fill_cart(client, headers, [(catalog["phone_id"], 1)])
    response = await client.post(
        "/api/v1/orders",
        json={"full_name": "I", "phone": "abc", "address": ""},
        headers=headers,
    )
    assert response.status_code == 422


async def test_list_my_orders(client, auth_headers, catalog, order_payload):
    headers = await auth_headers(login="alice")
    await _fill_cart(client, headers, [(catalog["phone_id"], 1)])
    await client.post("/api/v1/orders", json=order_payload, headers=headers)
    await _fill_cart(client, headers, [(catalog["laptop_id"], 1)])
    await client.post("/api/v1/orders", json=order_payload, headers=headers)

    response = await client.get("/api/v1/orders", headers=headers)
    assert response.status_code == 200
    assert response.json()["total"] == 2

    filtered = await client.get("/api/v1/orders", params={"status": "created"}, headers=headers)
    assert filtered.json()["total"] == 2

    paid = await client.get("/api/v1/orders", params={"status": "paid"}, headers=headers)
    assert paid.json()["total"] == 0

    paginated = await client.get("/api/v1/orders", params={"page": 1, "size": 1}, headers=headers)
    assert len(paginated.json()["items"]) == 1
    assert paginated.json()["pages"] == 2


async def test_get_order_and_isolation(client, auth_headers, catalog, order_payload):
    alice_headers = await auth_headers(login="alice")
    bob_headers = await auth_headers(login="bob")
    await _fill_cart(client, alice_headers, [(catalog["phone_id"], 1)])
    created = await client.post("/api/v1/orders", json=order_payload, headers=alice_headers)
    order_id = created.json()["id"]

    own = await client.get(f"/api/v1/orders/{order_id}", headers=alice_headers)
    assert own.status_code == 200

    foreign = await client.get(f"/api/v1/orders/{order_id}", headers=bob_headers)
    assert foreign.status_code == 404

    missing = await client.get("/api/v1/orders/9999", headers=alice_headers)
    assert missing.status_code == 404


async def test_cancel_order_restores_stock(client, auth_headers, catalog, order_payload):
    headers = await auth_headers(login="alice")
    await _fill_cart(client, headers, [(catalog["phone_id"], 2)])
    created = await client.post("/api/v1/orders", json=order_payload, headers=headers)
    order_id = created.json()["id"]

    cancelled = await client.post(f"/api/v1/orders/{order_id}/cancel", headers=headers)
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    phone = await client.get(f"/api/v1/products/{catalog['phone_id']}")
    assert phone.json()["stock"] == 5

    again = await client.post(f"/api/v1/orders/{order_id}/cancel", headers=headers)
    assert again.status_code == 400


async def test_admin_moves_order_through_statuses(client, auth_headers, catalog, order_payload):
    admin_headers = await auth_headers(login="root", role=UserRole.ADMIN)
    user_headers = await auth_headers(login="alice")
    await _fill_cart(client, user_headers, [(catalog["phone_id"], 1)])
    created = await client.post("/api/v1/orders", json=order_payload, headers=user_headers)
    order_id = created.json()["id"]

    forbidden = await client.patch(f"/api/v1/orders/{order_id}/status", json={"status": "paid"}, headers=user_headers)
    assert forbidden.status_code == 403

    invalid = await client.patch(
        f"/api/v1/orders/{order_id}/status", json={"status": "delivered"}, headers=admin_headers
    )
    assert invalid.status_code == 400

    paid = await client.patch(f"/api/v1/orders/{order_id}/status", json={"status": "paid"}, headers=admin_headers)
    assert paid.status_code == 200
    assert paid.json()["status"] == "paid"

    shipped = await client.patch(f"/api/v1/orders/{order_id}/status", json={"status": "shipped"}, headers=admin_headers)
    assert shipped.json()["status"] == "shipped"

    delivered = await client.patch(
        f"/api/v1/orders/{order_id}/status", json={"status": "delivered"}, headers=admin_headers
    )
    assert delivered.json()["status"] == "delivered"

    user_view = await client.get(f"/api/v1/orders/{order_id}", headers=user_headers)
    assert user_view.json()["status"] == "delivered"


async def test_admin_cancels_paid_order_and_restores_stock(client, auth_headers, catalog, order_payload):
    admin_headers = await auth_headers(login="root", role=UserRole.ADMIN)
    user_headers = await auth_headers(login="alice")
    await _fill_cart(client, user_headers, [(catalog["laptop_id"], 2)])
    created = await client.post("/api/v1/orders", json=order_payload, headers=user_headers)
    order_id = created.json()["id"]
    await client.patch(f"/api/v1/orders/{order_id}/status", json={"status": "paid"}, headers=admin_headers)

    cancelled = await client.patch(
        f"/api/v1/orders/{order_id}/status", json={"status": "cancelled"}, headers=admin_headers
    )
    assert cancelled.status_code == 200

    laptop = await client.get(f"/api/v1/products/{catalog['laptop_id']}")
    assert laptop.json()["stock"] == 3


async def test_admin_lists_all_orders(client, auth_headers, catalog, order_payload):
    admin_headers = await auth_headers(login="root", role=UserRole.ADMIN)
    alice_headers = await auth_headers(login="alice")
    bob_headers = await auth_headers(login="bob")
    admin_me = await client.get("/api/v1/auth/me", headers=admin_headers)
    alice_me = await client.get("/api/v1/auth/me", headers=alice_headers)

    await _fill_cart(client, alice_headers, [(catalog["phone_id"], 1)])
    await client.post("/api/v1/orders", json=order_payload, headers=alice_headers)
    await _fill_cart(client, bob_headers, [(catalog["laptop_id"], 1)])
    await client.post("/api/v1/orders", json=order_payload, headers=bob_headers)

    all_orders = await client.get("/api/v1/orders/admin/all", headers=admin_headers)
    assert all_orders.status_code == 200
    assert all_orders.json()["total"] == 2

    by_user = await client.get(
        "/api/v1/orders/admin/all", params={"user_id": alice_me.json()["id"]}, headers=admin_headers
    )
    assert by_user.json()["total"] == 1
    assert by_user.json()["items"][0]["user_id"] == alice_me.json()["id"]

    forbidden = await client.get("/api/v1/orders/admin/all", headers=alice_headers)
    assert forbidden.status_code == 403
    assert admin_me.json()["role"] == UserRole.ADMIN.value


async def test_orders_require_auth(client, order_payload):
    assert (await client.get("/api/v1/orders")).status_code == 401
    assert (await client.post("/api/v1/orders", json=order_payload)).status_code == 401
