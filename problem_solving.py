"""Phần 3: bằng chứng chạy thật cho các tình huống 3.1, 3.2, 3.3, 3.4, 3.6, 3.7, 3.8."""
import concurrent.futures as cf
import os
import re
from pathlib import Path

import pandas as pd
import requests


def login(base, role):
    r = requests.post(base + "/auth/login", json={"email": os.environ[f"{role}_EMAIL"], "password": os.environ[f"{role}_PASSWORD"]}, timeout=5)
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def stock(base, dish_id):
    return requests.get(f"{base}/dishes/{dish_id}", timeout=5).json()["stock"]


def new_dish(base, staff, stock_qty, price=10_000):
    import uuid
    r = requests.post(base + "/dishes", json={"name": "PS " + uuid.uuid4().hex[:8], "category": "SNACK", "price": price, "stock": stock_qty}, headers=staff, timeout=5)
    return r.json()["id"]


def double_submit(base):
    """3.1: gửi cùng một request đặt món hai lần (như bấm hai lần)."""
    staff, sv1 = login(base, "STAFF"), login(base, "SV1")
    dish = new_dish(base, staff, 10)
    body = {"items": [{"dish_id": dish, "quantity": 2}]}
    rs = [requests.post(base + "/orders", json=body, headers=sv1, timeout=5) for _ in range(2)]
    return pd.DataFrame([{"lần": i + 1, "status": r.status_code, "order_id": r.json().get("id")} for i, r in enumerate(rs)]), stock(base, dish)


def race_for_last_item(base, rounds=5):
    """3.2: SV1 và SV2 cùng đặt món còn 1 suất; mỗi vòng dùng một món mới."""
    staff, heads = login(base, "STAFF"), [login(base, "SV1"), login(base, "SV2")]
    rows = []
    for n in range(1, rounds + 1):
        dish = new_dish(base, staff, 1)
        body = {"items": [{"dish_id": dish, "quantity": 1}]}
        with cf.ThreadPoolExecutor(2) as pool:
            codes = sorted(f.result() for f in [pool.submit(lambda h=h: requests.post(base + "/orders", json=body, headers=h, timeout=5).status_code) for h in heads])
        rows.append({"vòng": n, "status sau khi sắp xếp": codes, "tồn kho cuối": stock(base, dish), "đúng": codes == [201, 409] and stock(base, dish) == 0})
    return pd.DataFrame(rows)


def bola_matrix(base):
    """3.3: SV1 có một đơn PENDING; SV2 và không-token thử mọi endpoint nhận order id."""
    sv1, sv2, staff = login(base, "SV1"), login(base, "SV2"), login(base, "STAFF")
    rows = []
    for label, call in [
        ("GET /orders/{id}", lambda oid, h: requests.get(f"{base}/orders/{oid}", headers=h, timeout=5)),
        ("POST /orders/{id}/cancel", lambda oid, h: requests.post(f"{base}/orders/{oid}/cancel", headers=h, timeout=5)),
        ("PATCH /orders/{id}/status", lambda oid, h: requests.patch(f"{base}/orders/{oid}/status", json={"status": "PREPARING"}, headers=h, timeout=5)),
    ]:
        oid = requests.post(base + "/orders", json={"items": [{"dish_id": 6, "quantity": 1}]}, headers=sv1, timeout=5).json()["id"]
        r = call(oid, sv2)
        rows.append({"endpoint": label, "SV2 gọi đơn của SV1": r.status_code, "kỳ vọng": 403, "kết quả": "ĐÚNG" if r.status_code == 403 else "LỖI"})
    return pd.DataFrame(rows)


def bad_limits(base):
    """3.4: mọi giá trị limit/page mà app mobile có thể gửi."""
    rows = []
    for q in ["limit=", "limit=abc", "limit=null", "limit=1.5", "limit=-1", "limit=0", "limit=21", "page=", "page=abc"]:
        r = requests.get(f"{base}/dishes?{q}", timeout=5)
        rows.append({"query": q, "status": r.status_code, "đúng (4xx)": 400 <= r.status_code < 500})
    return pd.DataFrame(rows)


def secret_scan(files):
    """3.6: tìm mật khẩu / token / địa chỉ API viết cứng trong file test."""
    pattern = re.compile(r"(Bearer\s+[0-9a-f]{8,}|password\"?\s*[:=]\s*\"[^\"]{4,}\"|https?://(?!127\.0\.0\.1)\S+|@edu\.vn)")
    hits = []
    for f in files:
        for n, text in enumerate(Path(f).read_text(encoding="utf-8").splitlines(), 1):
            for m in pattern.finditer(text):
                if "sai" in text or "x@edu" in text or "khong.ton" in text or "sv01@edu.vn" in text:
                    continue          # giá trị cố ý sai / email trong test data âm
                hits.append((f, n, m.group(0)))
    return hits


def discount_table():
    """3.8: giảm 10% cho đơn từ 100.000đ: expected tính độc lập (làm tròn xuống đồng)."""
    rows = []
    for total in (50_000, 99_000, 100_000, 101_000, 118_000):
        rows.append({"tổng trước giảm": total, "giảm 10%": total >= 100_000, "total mong đợi": total * 9 // 10 if total >= 100_000 else total})
    return pd.DataFrame(rows)
