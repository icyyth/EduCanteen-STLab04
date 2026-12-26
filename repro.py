"""STEP 5: gửi lại bằng tay (requests) các request của test FAIL để xác nhận lỗi nằm ở API. python repro.py <base_url>"""
import sys

import requests

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
import os


def login(role):
    r = requests.post(BASE + "/auth/login", json={"email": os.environ[f"{role}_EMAIL"], "password": os.environ[f"{role}_PASSWORD"]}, timeout=5)
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def show(title, r, extra=""):
    print(f"{title}\n    -> {r.status_code} {r.text[:110].strip()!r} {extra}")


staff, sv1, sv2 = login("STAFF"), login("SV1"), login("SV2")
stock = lambda i: requests.get(f"{BASE}/dishes/{i}", timeout=5).json().get("stock")

print("DEF-01  limit không phải số")
for q in ("limit=abc", "limit=", "limit=1.5"):
    show(f"  GET /dishes?{q}", requests.get(f"{BASE}/dishes?{q}", timeout=5))
print("DEF-07  id chứa chữ số Unicode")
show("  GET /dishes/²", requests.get(BASE + "/dishes/%C2%B2", timeout=5))
print("DEF-02  available của món hết hàng (id 8, stock 0)")
show("  GET /dishes/8", requests.get(BASE + "/dishes/8", timeout=5))
print("DEF-03  STUDENT xóa món")
d = requests.post(BASE + "/dishes", json={"name": "Món để thử xóa", "category": "SNACK", "price": 10000, "stock": 1}, headers=staff, timeout=5).json()
show(f"  SV1 DELETE /dishes/{d['id']}", requests.delete(f"{BASE}/dishes/{d['id']}", headers=sv1, timeout=5))
show(f"  GET /dishes/{d['id']} sau đó", requests.get(f"{BASE}/dishes/{d['id']}", timeout=5))
print("DEF-04  đơn 2 dòng: dòng 1 đủ hàng (món 1, kho trước =", stock(1), "), dòng 2 thiếu hàng (món 10, stock 2, đặt 5)")
r = requests.post(BASE + "/orders", json={"items": [{"dish_id": 1, "quantity": 2}, {"dish_id": 10, "quantity": 5}]}, headers=sv1, timeout=5)
show("  SV1 POST /orders", r, f"| kho món 1 sau đó = {stock(1)}")
print("DEF-05  SV2 hủy đơn của SV1")
o = requests.post(BASE + "/orders", json={"items": [{"dish_id": 6, "quantity": 1}]}, headers=sv1, timeout=5).json()
show(f"  SV2 POST /orders/{o['id']}/cancel", requests.post(f"{BASE}/orders/{o['id']}/cancel", headers=sv2, timeout=5))
print("DEF-06  PATCH status {} trên đơn DONE")
o2 = requests.post(BASE + "/orders", json={"items": [{"dish_id": 7, "quantity": 1}]}, headers=sv1, timeout=5).json()
for step in ("PREPARING", "DONE"):
    requests.patch(f"{BASE}/orders/{o2['id']}/status", json={"status": step}, headers=staff, timeout=5)
show(f"  STAFF PATCH /orders/{o2['id']}/status {{}}", requests.patch(f"{BASE}/orders/{o2['id']}/status", json={}, headers=staff, timeout=5))
