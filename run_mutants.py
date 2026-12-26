"""Mutant trên bản v2: sửa đúng một chỗ trong canteen_api.py, chạy bộ test đầy đủ và bộ chỉ kiểm tra status."""
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

from api_server import start_server, stop_server

MUTANTS = [
    ("M1", "line_total = quantity + price (không nhân)", '"line_total": line["quantity"] * dish["price"]',
     '"line_total": line["quantity"] + dish["price"]'),
    ("M2", "cho đặt vượt tồn kho đúng 1 phần", 'if line["quantity"] > dish["stock"]:', 'if line["quantity"] > dish["stock"] + 1:'),
    ("M3", "STUDENT tạo được món", 'async def create_dish(request: Request):\n    user, err = require(request, "STAFF")',
     'async def create_dish(request: Request):\n    user, err = require(request)'),
    ("M4", "giá tối đa 250.000 thay vì 200.000", "is_int(v, 1_000, 200_000)", "is_int(v, 1_000, 250_000)"),
    ("M5", "khóa sau 4 lần sai thay vì 3", "MAX_FAILED = 3", "MAX_FAILED = 4"),
    ("M6", "hủy đơn không trả lại kho", 'DISHES[line["dish_id"]]["stock"] += line["quantity"]',
     'DISHES[line["dish_id"]]["stock"] += 0'),
    ("M7", "xem đơn không kiểm tra chủ sở hữu",
     '    if user["role"] != "STAFF" and order["student_id"] != user["id"]:\n        return error(403, "FORBIDDEN", "Không phải đơn của bạn")\n    return order\n',
     "    return order\n"),
    ("M8", "DELETE trả 200 thay vì 204", "    del DISHES[did]\n    return Response(status_code=204)",
     '    del DISHES[did]\n    return {"deleted": did}'),
    ("M9", "available=true lọc cả món stock 0", 'found = [d for d in found if d["stock"] > 0]',
     'found = [d for d in found if d["stock"] >= 0]'),
]
FULL = ["test_dishes.py", "test_staff.py", "test_orders.py"]


def run(files, port=8200):
    """Trả về danh sách (REQ, tên test) FAIL của bộ test trên API mutant."""
    proc = start_server("canteen_api_mut", port, log_file="mutant.log", quiet=True)
    junit = Path("mutant_junit.xml")
    try:
        env = {**os.environ, "API_BASE": f"http://127.0.0.1:{port}", "PY_COLORS": "0"}
        subprocess.run([sys.executable, "-m", "pytest", "-q", "--color=no", "-p", "no:cacheprovider",
                        f"--junitxml={junit}", *files], capture_output=True, text=True, env=env)
    finally:
        stop_server(proc)
    out = []
    for case in ET.parse(junit).iter("testcase"):
        if case.find("failure") is not None or case.find("error") is not None:
            m = re.match(r"TestReq(\d+)", case.get("classname", "").split(".")[-1])
            out.append((f"REQ-{m.group(1)}" if m else "status-only", case.get("name")))
    junit.unlink()
    return out


def run_all(out_csv="reports/mutants.csv"):
    source = Path("canteen_api.py").read_text(encoding="utf-8")
    rows = []
    for mid, desc, old, new in MUTANTS:
        assert source.count(old) == 1, mid
        Path("canteen_api_mut.py").write_text(source.replace(old, new), encoding="utf-8")
        full, status_only = run(FULL), run(["demo_status_only.py"])
        reqs = sorted({r for r, _ in full})
        rows.append({"mutant": mid, "mô tả": desc, "bộ đầy đủ": "KILLED" if full else "SURVIVED",
                     "số test đỏ": len(full), "REQ phát hiện": ", ".join(reqs) or "-",
                     "test phát hiện đầu tiên": full[0][1][:70] if full else "-",
                     "chỉ status": "KILLED" if status_only else "SURVIVED"})
    Path("canteen_api_mut.py").unlink()
    df = pd.DataFrame(rows)
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    return df


if __name__ == "__main__":
    print(run_all().to_string(index=False))
