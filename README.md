# EduCanteen API – STLab04 (API & REST API Testing)

- **MSSV:** 23110164 – **Họ tên:** Lương Thị Thu Huyền – **Lớp:** [điền lớp]
- **Notebook đã chạy:** `23110164_LuongThiThuHuyen_STLab04.ipynb`
- **Báo cáo:** `23110164_LuongThiThuHuyen_STLab04.pdf`

## Kết quả
| Phiên bản | Executed | PASS | FAIL | BLOCKED | REQ phủ |
|---|---|---|---|---|---|
| v1 (`canteen_api_v1.py`, chưa sửa) | 216 | 201 | 15 | 0 | 12/12 |
| v2 (`canteen_api.py`, đã sửa) | 216 | 216 | 0 | 0 | 12/12 |

42 positive, 141 negative, 33 edge, 25 auth test; 85 hàm test, 37 hàm dùng `parametrize`. 7 defect (xem `docs/defect_reports.md`).
Mutant: 9/9 bị bộ test đầy đủ phát hiện, bộ chỉ kiểm tra status code chỉ phát hiện 1/9 (`reports/mutants.csv`).

## Cấu trúc
```
canteen_api.py            # API v2 (đã sửa)         canteen_api_v1.py   # API v1 gốc
api_server.py             # bật/tắt API nền          test_report.py      # file mẫu của giảng viên, giữ nguyên
schemas.py conftest.py    # JSON Schema, fixture
test_dishes.py            # REQ-01..03      test_staff.py   # REQ-04..07      test_orders.py  # REQ-08..12
run_report.py             # xuất Test Report: python run_report.py v1 canteen_api_v1
apply_fixes.py            # áp dụng DEF-01..DEF-07 lên bản v1
run_mutants.py  demo_*.py repro.py problem_solving.py
docs/test_data.csv  docs/defect_reports.md
reports/v1  reports/v2    # xlsx, dashboard.html, pytest_report.html, csv, junit.xml, chart.png
reports/mutants.csv
```

## Chạy lại từ môi trường sạch
```bash
pip install -r requirements.txt
# Tài khoản test: KHÔNG nằm trong code test, đọc từ biến môi trường
export STAFF_EMAIL=staff@edu.vn  STAFF_PASSWORD=Staff@123
export SV1_EMAIL=sv01@edu.vn     SV1_PASSWORD=Sv01@123
export SV2_EMAIL=sv02@edu.vn     SV2_PASSWORD=Sv02@123
export SV3_EMAIL=sv03@edu.vn     SV3_PASSWORD=Sv03@123
python run_report.py v1 canteen_api_v1     # 201 PASS, 15 FAIL  -> reports/v1
python run_report.py v2 canteen_api        # 216 PASS           -> reports/v2
python run_mutants.py                      # bảng mutant
```
Các tài khoản trên là tài khoản giả của API học tập (khai báo trong `canteen_api.py`), không phải bí mật thật.
Mỗi lượt chạy phải bật API mới (`run_report.py` tự làm): test khóa tài khoản dùng SV3 và chỉ chạy đúng một lần trên mỗi phiên API.
Chạy pytest tay: bật `uvicorn canteen_api:app --port 8000`, đặt `API_BASE` nếu dùng cổng khác, rồi `pytest -q`.
