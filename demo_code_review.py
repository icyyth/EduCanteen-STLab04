"""Code interview (Phần 4.1): các test đã viết lại. Lớp TestOldD là bản SAI để chứng minh nó không phát hiện lỗi."""
import os

import pytest
import requests
from jsonschema import validate

from conftest import ApiClient, dish_payload
from schemas import ORDER


# ---- A: không dùng r.ok, assert đúng 201 + body, dữ liệu tự dọn nhờ fixture create_dish
def test_a_create_dish_rewritten(api, create_dish):
    payload = dish_payload(name="Chè đậu QA", category="SNACK", price=12_000, stock=5)
    r = create_dish(**payload)
    assert r.status_code == 201                      # r.ok đúng với mọi status < 400 (200, 204, 301...)
    assert r.json()["name"] == payload["name"] and r.headers["Location"].endswith(f"/dishes/{r.json()['id']}")


# ---- B: cấu hình từ biến môi trường, token từ fixture, timeout, dữ liệu tự tạo thay vì sửa món 1
def test_b_staff_can_patch_rewritten(api, staff_headers, new_dish):
    r = api.patch(f"/dishes/{new_dish['id']}", json={"stock": 0}, headers=staff_headers)   # BASE_URL, timeout nằm trong ApiClient
    assert r.status_code == 200 and r.json()["stock"] == 0
    assert api.get(f"/dishes/{new_dish['id']}").json()["available"] is False


# ---- C: mỗi test tự tạo đơn bằng fixture, không dùng biến global
def test_c_cancel_order_rewritten(api, order, sv1_headers, new_dish):
    placed = order(sv1_headers, [{"dish_id": new_dish["id"], "quantity": 1}])
    assert placed.status_code == 201
    r = api.post(f"/orders/{placed.json()['id']}/cancel", headers=sv1_headers)
    assert r.status_code == 200 and r.json()["status"] == "CANCELLED"


# ---- D: expected tính độc lập từ dữ liệu gốc (cơm gà 35.000, trà đào 15.000)
class TestOldD:
    def test_order_total_old(self, api, order, sv1_headers):
        body = order(sv1_headers, [{"dish_id": 1, "quantity": 2}, {"dish_id": 6, "quantity": 1}]).json()
        assert body["total"] == sum(line["line_total"] for line in body["items"])      # expected lấy từ response


class TestNewD:
    def test_order_total_new(self, api, order, sv1_headers):
        body = order(sv1_headers, [{"dish_id": 1, "quantity": 2}, {"dish_id": 6, "quantity": 1}]).json()
        validate(body, ORDER)
        assert [x["unit_price"] for x in body["items"]] == [35_000, 15_000]
        assert [x["line_total"] for x in body["items"]] == [70_000, 15_000]
        assert body["total"] == 85_000                                                  # 2×35.000 + 1×15.000
