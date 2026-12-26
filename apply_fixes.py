"""Áp dụng 7 bản sửa DEF-01..DEF-07 lên canteen_api.py (bản gốc được giữ ở canteen_api_v1.py)."""
from pathlib import Path

source = Path("canteen_api.py").read_text(encoding="utf-8")
Path("canteen_api_v1.py").write_text(source, encoding="utf-8")        # giữ bản cũ làm bằng chứng
fixes = [
    # DEF-01 (REQ-01, REQ-12): limit không phải số -> int() ném ValueError -> 500
    ("    page_no, size = parse_id(page), int(limit)\n",
     "    page_no, size = parse_id(page), parse_id(limit)   # DEF-01: không dùng int() trực tiếp\n"),
    ("    if size < 1 or size > 20:\n",
     "    if size is None or not 1 <= size <= 20:           # DEF-01\n"),
    # DEF-02 (REQ-03): available phải là stock > 0
    ('"available": dish["stock"] >= 0}', '"available": dish["stock"] > 0}   # DEF-02'),
    # DEF-03 (REQ-05): DELETE /dishes chỉ STAFF
    ("def delete_dish(dish_id: str, request: Request):\n    user, err = require(request)\n",
     'def delete_dish(dish_id: str, request: Request):\n    user, err = require(request, "STAFF")   # DEF-03\n'),
    # DEF-04 (REQ-09): chỉ trừ kho sau khi MỌI dòng đã hợp lệ
    ('        dish["stock"] -= line["quantity"]\n', ""),
    ('    oid = NEXT_ID["order"]\n    NEXT_ID["order"] += 1\n    ORDERS[oid] = {"id": oid, "student_id"',
     '    for item in lines:                                  # DEF-04: trừ kho sau khi kiểm tra xong mọi dòng\n'
     '        DISHES[item["dish_id"]]["stock"] -= item["quantity"]\n'
     '    oid = NEXT_ID["order"]\n    NEXT_ID["order"] += 1\n    ORDERS[oid] = {"id": oid, "student_id"'),
    # DEF-05 (REQ-11): hủy đơn phải là chủ đơn hoặc STAFF
    ('    if order["status"] != "PENDING":\n        return error(409, "INVALID_STATUS"',
     '    if user["role"] != "STAFF" and order["student_id"] != user["id"]:   # DEF-05\n'
     '        return error(403, "FORBIDDEN", "Không phải đơn của bạn")\n'
     '    if order["status"] != "PENDING":\n        return error(409, "INVALID_STATUS"'),
    # DEF-06 (REQ-12): đơn DONE/CANCELLED không có bước kế tiếp -> 409, không KeyError
    ('    if body.get("status") != NEXT_STATUS.get(order["status"]):',
     '    if order["status"] not in NEXT_STATUS or body.get("status") != NEXT_STATUS[order["status"]]:   # DEF-06'),
    # DEF-07 (REQ-03, REQ-12): chữ số Unicode như "²" làm int() lỗi -> 500
    ("    return int(raw) if raw.isdigit() else None\n",
     "    return int(raw) if raw.isascii() and raw.isdigit() else None   # DEF-07\n"),
]
for old, new in fixes:
    assert source.count(old) == 1, old
    source = source.replace(old, new)
Path("canteen_api.py").write_text(source, encoding="utf-8")
print("Đã áp dụng", len(fixes), "bản sửa")
