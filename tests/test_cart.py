async def test_add_item_to_cart(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    response = await client.post(
        "/api/v1/cart/items",
        json={"product_id": catalog["phone_id"], "quantity": 2},
        headers=headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["quantity"] == 2
    assert body["subtotal"] == 2000.0
    assert body["product"]["name"] == "Nova Phone"


async def test_add_same_item_increases_quantity(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    payload = {"product_id": catalog["phone_id"], "quantity": 2}
    first = await client.post("/api/v1/cart/items", json=payload, headers=headers)
    second = await client.post(
        "/api/v1/cart/items", json={"product_id": catalog["phone_id"], "quantity": 1}, headers=headers
    )
    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["quantity"] == 3

    cart = await client.get("/api/v1/cart", headers=headers)
    assert cart.json()["total"] == 1
    assert cart.json()["total_quantity"] == 3


async def test_cart_totals_and_pagination(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    await client.post("/api/v1/cart/items", json={"product_id": catalog["phone_id"], "quantity": 2}, headers=headers)
    await client.post(
        "/api/v1/cart/items", json={"product_id": catalog["python_book_id"], "quantity": 3}, headers=headers
    )

    cart = await client.get("/api/v1/cart", headers=headers)
    assert cart.status_code == 200
    body = cart.json()
    assert body["total"] == 2
    assert body["total_quantity"] == 5
    assert body["total_price"] == 3500.0
    assert body["pages"] == 1

    paginated = await client.get("/api/v1/cart", params={"page": 2, "size": 1}, headers=headers)
    assert len(paginated.json()["items"]) == 1
    assert paginated.json()["pages"] == 2


async def test_add_item_beyond_stock(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    response = await client.post(
        "/api/v1/cart/items",
        json={"product_id": catalog["laptop_id"], "quantity": 4},
        headers=headers,
    )
    assert response.status_code == 409

    await client.post("/api/v1/cart/items", json={"product_id": catalog["laptop_id"], "quantity": 2}, headers=headers)
    over_limit = await client.post(
        "/api/v1/cart/items",
        json={"product_id": catalog["laptop_id"], "quantity": 2},
        headers=headers,
    )
    assert over_limit.status_code == 409


async def test_add_out_of_stock_product(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    response = await client.post(
        "/api/v1/cart/items",
        json={"product_id": catalog["algo_book_id"], "quantity": 1},
        headers=headers,
    )
    assert response.status_code == 409


async def test_add_unknown_product(client, auth_headers):
    headers = await auth_headers(login="alice")
    response = await client.post("/api/v1/cart/items", json={"product_id": 9999, "quantity": 1}, headers=headers)
    assert response.status_code == 404


async def test_cart_validation(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    zero = await client.post(
        "/api/v1/cart/items",
        json={"product_id": catalog["phone_id"], "quantity": 0},
        headers=headers,
    )
    assert zero.status_code == 422

    too_many = await client.post(
        "/api/v1/cart/items",
        json={"product_id": catalog["phone_id"], "quantity": 100},
        headers=headers,
    )
    assert too_many.status_code == 422


async def test_update_cart_item(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    created = await client.post(
        "/api/v1/cart/items",
        json={"product_id": catalog["phone_id"], "quantity": 1},
        headers=headers,
    )
    item_id = created.json()["id"]

    updated = await client.patch(f"/api/v1/cart/items/{item_id}", json={"quantity": 4}, headers=headers)
    assert updated.status_code == 200
    assert updated.json()["quantity"] == 4
    assert updated.json()["subtotal"] == 4000.0

    too_many = await client.patch(f"/api/v1/cart/items/{item_id}", json={"quantity": 6}, headers=headers)
    assert too_many.status_code == 409

    missing = await client.patch("/api/v1/cart/items/9999", json={"quantity": 1}, headers=headers)
    assert missing.status_code == 404


async def test_remove_cart_item(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    created = await client.post(
        "/api/v1/cart/items",
        json={"product_id": catalog["phone_id"], "quantity": 1},
        headers=headers,
    )
    item_id = created.json()["id"]
    response = await client.delete(f"/api/v1/cart/items/{item_id}", headers=headers)
    assert response.status_code == 204

    cart = await client.get("/api/v1/cart", headers=headers)
    assert cart.json()["total"] == 0

    again = await client.delete(f"/api/v1/cart/items/{item_id}", headers=headers)
    assert again.status_code == 404


async def test_cart_items_are_isolated_between_users(client, auth_headers, catalog):
    alice_headers = await auth_headers(login="alice")
    bob_headers = await auth_headers(login="bob")
    created = await client.post(
        "/api/v1/cart/items",
        json={"product_id": catalog["phone_id"], "quantity": 1},
        headers=alice_headers,
    )
    item_id = created.json()["id"]

    response = await client.patch(f"/api/v1/cart/items/{item_id}", json={"quantity": 2}, headers=bob_headers)
    assert response.status_code == 404
    assert (await client.get("/api/v1/cart", headers=bob_headers)).json()["total"] == 0


async def test_clear_cart(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    await client.post("/api/v1/cart/items", json={"product_id": catalog["phone_id"], "quantity": 1}, headers=headers)
    await client.post("/api/v1/cart/items", json={"product_id": catalog["laptop_id"], "quantity": 1}, headers=headers)

    response = await client.delete("/api/v1/cart", headers=headers)
    assert response.status_code == 204
    cart = await client.get("/api/v1/cart", headers=headers)
    assert cart.json()["total"] == 0
    assert cart.json()["total_price"] == 0


async def test_cart_requires_auth(client, catalog):
    response = await client.get("/api/v1/cart")
    assert response.status_code == 401
    response = await client.post("/api/v1/cart/items", json={"product_id": catalog["phone_id"], "quantity": 1})
    assert response.status_code == 401
