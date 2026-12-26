"""Cấu hình chung cho test EduCanteen API: base URL, client có timeout, token, dữ liệu tự tạo và tự dọn."""
import os
import uuid

import pytest
import requests
from jsonschema import validate

from schemas import ERROR

BASE_URL = os.environ.get("API_BASE", "http://127.0.0.1:8000")   # đổi môi trường chỉ bằng biến API_BASE
TIMEOUT = 5                                                        # giây: không bao giờ treo mãi


class ApiClient(requests.Session):
    """requests.Session gắn sẵn base URL và timeout: api.get("/dishes") là đủ."""

    def request(self, method, path, **kwargs):
        kwargs.setdefault("timeout", TIMEOUT)
        return super().request(method, BASE_URL + path, **kwargs)


@pytest.fixture(scope="session")
def api():
    with ApiClient() as client:
        yield client


def account(role):
    """Đọc tài khoản test từ biến môi trường, không viết mật khẩu vào code test."""
    email, password = os.environ.get(f"{role}_EMAIL"), os.environ.get(f"{role}_PASSWORD")
    if not email or not password:
        pytest.exit(f"Chưa đặt biến môi trường {role}_EMAIL / {role}_PASSWORD")
    return {"email": email, "password": password}


def bearer(api, role):
    r = api.post("/auth/login", json=account(role))
    assert r.status_code == 200, f"Không đăng nhập được {role}: {r.text}"
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def staff_headers(api):
    return bearer(api, "STAFF")


@pytest.fixture(scope="session")
def sv1_headers(api):
    return bearer(api, "SV1")


@pytest.fixture(scope="session")
def sv2_headers(api):
    return bearer(api, "SV2")


def is_json(response):
    return response.headers.get("Content-Type", "").startswith("application/json")


def check_error(r, status, code=None, field=None):
    """Kiểm tra gọn một response lỗi: status, Content-Type JSON, schema ERROR, code, field."""
    assert r.status_code == status, f"expected {status}, got {r.status_code}: {r.text[:200]}"
    assert is_json(r), r.headers.get("Content-Type")
    body = r.json()
    validate(body, ERROR)
    if code:
        assert body["error"]["code"] == code
    if field:
        assert body["error"].get("field") == field
    return body["error"]


def dish_payload(**changes):
    """Body hợp lệ cho POST /dishes; mỗi lần gọi một tên món mới (không bao giờ trùng giữa các lượt chạy)."""
    return {"name": f"QA {uuid.uuid4().hex[:10]}", "category": "SNACK", "price": 25_000, "stock": 10, **changes}


@pytest.fixture
def create_dish(api, staff_headers):
    """Factory: tạo món bằng API, ghi lại id, xóa hết sau test (kể cả khi test FAIL)."""
    created = []

    def _create(**changes):
        r = api.post("/dishes", json=dish_payload(**changes), headers=staff_headers)
        if r.status_code == 201:
            created.append(r.json()["id"])
        return r

    yield _create
    for dish_id in created:
        api.delete(f"/dishes/{dish_id}", headers=staff_headers)


@pytest.fixture
def new_dish(create_dish):
    """Một món mới: giá 25.000, tồn kho 10."""
    r = create_dish()
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture
def order(api, staff_headers, create_dish):
    """Factory: đặt món bằng API; sau test STAFF hủy các đơn còn PENDING (trả lại kho) rồi mới xóa món."""
    placed = []

    def _place(headers, items):
        r = api.post("/orders", json={"items": items}, headers=headers)
        if r.status_code == 201:
            placed.append(r.json()["id"])
        return r

    yield _place
    for order_id in placed:
        api.post(f"/orders/{order_id}/cancel", headers=staff_headers)   # 409 nếu đơn không còn PENDING: bỏ qua


def stock_of(api, dish_id):
    """Đọc lại tồn kho thật trên server (không tin response của POST)."""
    r = api.get(f"/dishes/{dish_id}")
    assert r.status_code == 200, r.text
    return r.json()["stock"]
