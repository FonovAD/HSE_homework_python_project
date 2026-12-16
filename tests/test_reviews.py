from app.models.enums import UserRole


async def test_create_review_recalculates_rating(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    product_id = catalog["phone_id"]
    response = await client.post(
        f"/api/v1/products/{product_id}/reviews",
        json={"rating": 5, "text": "Excellent phone"},
        headers=headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["rating"] == 5
    assert body["user"]["login"] == "alice"

    product = await client.get(f"/api/v1/products/{product_id}")
    assert product.json()["rating"] == 5.0
    assert product.json()["rating_count"] == 1


async def test_average_rating_of_several_reviews(client, auth_headers, catalog):
    alice_headers = await auth_headers(login="alice")
    bob_headers = await auth_headers(login="bob")
    product_id = catalog["phone_id"]

    await client.post(
        f"/api/v1/products/{product_id}/reviews", json={"rating": 5, "text": "Great"}, headers=alice_headers
    )
    await client.post(f"/api/v1/products/{product_id}/reviews", json={"rating": 3, "text": "Okay"}, headers=bob_headers)

    product = await client.get(f"/api/v1/products/{product_id}")
    assert product.json()["rating"] == 4.0
    assert product.json()["rating_count"] == 2


async def test_duplicate_review_is_rejected(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    product_id = catalog["phone_id"]
    payload = {"rating": 5, "text": "Great"}
    assert (
        await client.post(f"/api/v1/products/{product_id}/reviews", json=payload, headers=headers)
    ).status_code == 201
    duplicate = await client.post(f"/api/v1/products/{product_id}/reviews", json=payload, headers=headers)
    assert duplicate.status_code == 409


async def test_review_validation(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    product_id = catalog["phone_id"]
    too_high = await client.post(
        f"/api/v1/products/{product_id}/reviews", json={"rating": 6, "text": "Bad"}, headers=headers
    )
    assert too_high.status_code == 422

    too_low = await client.post(
        f"/api/v1/products/{product_id}/reviews", json={"rating": 0, "text": "Bad"}, headers=headers
    )
    assert too_low.status_code == 422

    empty_text = await client.post(
        f"/api/v1/products/{product_id}/reviews", json={"rating": 5, "text": ""}, headers=headers
    )
    assert empty_text.status_code == 422


async def test_review_unknown_product(client, auth_headers):
    headers = await auth_headers(login="alice")
    response = await client.post("/api/v1/products/9999/reviews", json={"rating": 5, "text": "Nice"}, headers=headers)
    assert response.status_code == 404


async def test_review_requires_auth(client, catalog):
    response = await client.post(f"/api/v1/products/{catalog['phone_id']}/reviews", json={"rating": 5, "text": "Nice"})
    assert response.status_code == 401


async def test_list_reviews_with_filter(client, auth_headers, catalog):
    alice_headers = await auth_headers(login="alice")
    bob_headers = await auth_headers(login="bob")
    product_id = catalog["phone_id"]
    await client.post(
        f"/api/v1/products/{product_id}/reviews", json={"rating": 5, "text": "Great"}, headers=alice_headers
    )
    await client.post(f"/api/v1/products/{product_id}/reviews", json={"rating": 3, "text": "Okay"}, headers=bob_headers)

    all_reviews = await client.get(f"/api/v1/products/{product_id}/reviews")
    assert all_reviews.status_code == 200
    assert all_reviews.json()["total"] == 2

    filtered = await client.get(f"/api/v1/products/{product_id}/reviews", params={"rating": 3})
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["user"]["login"] == "bob"

    paginated = await client.get(f"/api/v1/products/{product_id}/reviews", params={"page": 1, "size": 1})
    assert len(paginated.json()["items"]) == 1
    assert paginated.json()["pages"] == 2

    missing = await client.get("/api/v1/products/9999/reviews")
    assert missing.status_code == 404


async def test_update_review(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    product_id = catalog["phone_id"]
    created = await client.post(
        f"/api/v1/products/{product_id}/reviews", json={"rating": 5, "text": "Great"}, headers=headers
    )
    review_id = created.json()["id"]

    response = await client.patch(f"/api/v1/reviews/{review_id}", json={"rating": 4, "text": "Good"}, headers=headers)
    assert response.status_code == 200
    assert response.json()["rating"] == 4

    product = await client.get(f"/api/v1/products/{product_id}")
    assert product.json()["rating"] == 4.0


async def test_update_review_forbidden_for_foreign_user(client, auth_headers, catalog):
    alice_headers = await auth_headers(login="alice")
    bob_headers = await auth_headers(login="bob")
    created = await client.post(
        f"/api/v1/products/{catalog['phone_id']}/reviews",
        json={"rating": 5, "text": "Great"},
        headers=alice_headers,
    )
    review_id = created.json()["id"]
    response = await client.patch(f"/api/v1/reviews/{review_id}", json={"rating": 1}, headers=bob_headers)
    assert response.status_code == 403


async def test_admin_can_update_foreign_review(client, auth_headers, catalog):
    alice_headers = await auth_headers(login="alice")
    admin_headers = await auth_headers(login="root", role=UserRole.ADMIN)
    created = await client.post(
        f"/api/v1/products/{catalog['phone_id']}/reviews",
        json={"rating": 5, "text": "Great"},
        headers=alice_headers,
    )
    review_id = created.json()["id"]
    response = await client.patch(f"/api/v1/reviews/{review_id}", json={"text": "Moderated"}, headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["text"] == "Moderated"


async def test_delete_review_recalculates_rating(client, auth_headers, catalog):
    headers = await auth_headers(login="alice")
    product_id = catalog["phone_id"]
    created = await client.post(
        f"/api/v1/products/{product_id}/reviews", json={"rating": 5, "text": "Great"}, headers=headers
    )
    review_id = created.json()["id"]

    response = await client.delete(f"/api/v1/reviews/{review_id}", headers=headers)
    assert response.status_code == 204

    product = await client.get(f"/api/v1/products/{product_id}")
    assert product.json()["rating"] == 0.0
    assert product.json()["rating_count"] == 0

    missing = await client.delete(f"/api/v1/reviews/{review_id}", headers=headers)
    assert missing.status_code == 404


async def test_delete_review_forbidden_for_foreign_user(client, auth_headers, catalog):
    alice_headers = await auth_headers(login="alice")
    bob_headers = await auth_headers(login="bob")
    created = await client.post(
        f"/api/v1/products/{catalog['phone_id']}/reviews",
        json={"rating": 5, "text": "Great"},
        headers=alice_headers,
    )
    response = await client.delete(f"/api/v1/reviews/{created.json()['id']}", headers=bob_headers)
    assert response.status_code == 403
