import asyncio
import os
import sys
import uuid

import httpx

BASE_URL = os.getenv("SHOP_BASE_URL", "http://localhost:8000")
ADMIN_LOGIN = os.getenv("SEED_ADMIN_LOGIN", "admin")
ADMIN_PASSWORD = os.getenv("SEED_ADMIN_PASSWORD", "admin12345")
API = "/api/v1"


def log(message: str) -> None:
    print(f"  [ok] {message}", flush=True)


def check(response: httpx.Response, expected: int) -> dict:
    if response.status_code != expected:
        raise AssertionError(
            f"{response.request.method} {response.request.url} -> {response.status_code}: {response.text}"
        )
    return response.json() if response.content else {}


async def main() -> None:
    suffix = uuid.uuid4().hex[:6]
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=15.0) as client:
        print("E2E scenario started", flush=True)

        health = await client.get("/health")
        check(health, 200)
        log("service is alive")

        admin_login = check(
            await client.post(f"{API}/auth/login", json={"login": ADMIN_LOGIN, "password": ADMIN_PASSWORD}),
            200,
        )
        admin_headers = {"Authorization": f"Bearer {admin_login['access_token']}"}
        log("admin authenticated")

        category = check(
            await client.post(
                f"{API}/categories",
                json={"name": f"E2E category {suffix}", "description": "Created by the E2E script"},
                headers=admin_headers,
            ),
            201,
        )
        log(f"category created: id={category['id']}")

        product = check(
            await client.post(
                f"{API}/products",
                json={
                    "name": f"E2E product {suffix}",
                    "description": "Created by the E2E script",
                    "price": 4990.0,
                    "category_id": category["id"],
                    "stock": 10,
                },
                headers=admin_headers,
            ),
            201,
        )
        log(f"product created: id={product['id']}")

        buyer_login = f"buyer_{suffix}"
        check(
            await client.post(
                f"{API}/auth/register",
                json={
                    "first_name": "E2E",
                    "last_name": "Buyer",
                    "login": buyer_login,
                    "email": f"{buyer_login}@example.com",
                    "password": "buyer-password",
                },
            ),
            201,
        )
        buyer_tokens = check(
            await client.post(f"{API}/auth/login", json={"login": buyer_login, "password": "buyer-password"}),
            200,
        )
        buyer_headers = {"Authorization": f"Bearer {buyer_tokens['access_token']}"}
        log("buyer registered and authenticated")

        check(
            await client.get(
                f"{API}/products",
                params={"category_id": category["id"], "min_price": 100, "sort_by": "price", "sort_order": "asc"},
            ),
            200,
        )
        check(await client.get(f"{API}/products/{product['id']}", headers=buyer_headers), 200)
        history = check(await client.get(f"{API}/me/history", headers=buyer_headers), 200)
        log(f"catalog browsing recorded, history size={history['total']}")

        check(
            await client.post(
                f"{API}/cart/items",
                json={"product_id": product["id"], "quantity": 2},
                headers=buyer_headers,
            ),
            201,
        )
        cart = check(await client.get(f"{API}/cart", headers=buyer_headers), 200)
        log(f"cart total={cart['total_price']} quantity={cart['total_quantity']}")

        order = check(
            await client.post(
                f"{API}/orders",
                json={
                    "full_name": "E2E Buyer",
                    "phone": "+7 900 000-00-00",
                    "address": "Moscow, Tverskaya street, 1",
                    "comment": "Created by the E2E script",
                },
                headers=buyer_headers,
            ),
            201,
        )
        log(f"order created: id={order['id']} total={order['total']}")

        check(
            await client.post(
                f"{API}/products/{product['id']}/reviews",
                json={"rating": 5, "text": "Great product"},
                headers=buyer_headers,
            ),
            201,
        )
        rated = check(await client.get(f"{API}/products/{product['id']}"), 200)
        log(f"review published, product rating={rated['rating']}")

        recommendations = check(
            await client.get(f"{API}/recommendations", params={"limit": 5}, headers=buyer_headers), 200
        )
        log(f"recommendations received: {len(recommendations)}")

        check(
            await client.patch(f"{API}/orders/{order['id']}/status", json={"status": "paid"}, headers=admin_headers),
            200,
        )
        shipped = check(
            await client.patch(f"{API}/orders/{order['id']}/status", json={"status": "shipped"}, headers=admin_headers),
            200,
        )
        log(f"order status changed to {shipped['status']}")

        user_order = check(await client.get(f"{API}/orders/{order['id']}", headers=buyer_headers), 200)
        assert user_order["status"] == "shipped"

        check(
            await client.post(
                f"{API}/promos",
                json={
                    "title": f"E2E promo {suffix}",
                    "description": "Created by the E2E script",
                    "discount_percent": 10,
                },
                headers=admin_headers,
            ),
            201,
        )
        promos = check(await client.get(f"{API}/promos"), 200)
        log(f"promos visible: {promos['total']}")

        refreshed = check(
            await client.post(f"{API}/auth/refresh", json={"refresh_token": buyer_tokens["refresh_token"]}), 200
        )
        check(await client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {refreshed['access_token']}"}), 200)
        log("refresh token rotation works")

        print("E2E scenario finished successfully", flush=True)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except Exception as error:
        print(f"E2E scenario failed: {error}", file=sys.stderr)
        sys.exit(1)
