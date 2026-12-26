# Defect report – EduCanteen API v1 (7 defect, 15 test FAIL)

Mỗi lỗi đã được xác nhận bằng cách gửi lại request bằng tay (`repro.py`) trên API v1 chưa sửa. Expected lấy từ requirement, không sửa test.
Số dòng là dòng trong `canteen_api_v1.py`. Tài khoản: STAFF = staff, SV1/SV2 = sinh viên (đọc từ biến môi trường).

| ID | REQ | Test FAIL | Severity / Priority | Tóm tắt |
|---|---|---|---|---|
| DEF-01 | REQ-01, REQ-12 | TC-016, 017, 018, 205, 206, 207, 208 | Major / High | `GET /dishes?limit=abc` (hoặc rỗng, 1.5) trả 500 thay vì 422 |
| DEF-02 | REQ-03 | TC-035, 036 | Major / High | `available` luôn `true` kể cả khi `stock = 0` |
| DEF-03 | REQ-05 | TC-065 | **Critical** / Urgent | SV1 xóa được món (DELETE /dishes/{id} chỉ kiểm tra đăng nhập) |
| DEF-04 | REQ-09 | TC-156, 158 | Major / High | Đơn bị từ chối (409/404) vẫn trừ kho các dòng đứng trước |
| DEF-05 | REQ-11 | TC-175 | **Critical** / Urgent | SV2 hủy được đơn của SV1 (BOLA) |
| DEF-06 | REQ-12 | TC-186 | Major / Medium | `PATCH /orders/{id}/status` với body `{}` trên đơn DONE trả 500 |
| DEF-07 | REQ-03, REQ-12 | TC-209 | Minor / Low | `GET /dishes/²` trả 500 (chữ số Unicode) |

## DEF-01 – limit không phải số làm API trả 500
- **Trace:** REQ-01, REQ-12; TC-016/017/018 `test_negative_invalid_limit_returns_422[abc|''|1.5]`; TC-205..208 `test_negative_client_mistakes_never_return_5xx[...]`.
- **Reproduce:** không cần token. `GET /dishes?limit=abc`, `GET /dishes?limit=`, `GET /dishes?limit=1.5`, `GET /dishes?page=abc&limit=xyz`.
- **Expected:** `422 INVALID_PARAM`, `field = "limit"` (REQ-01); không bao giờ 5xx (REQ-12).
- **Actual:** `500 {"error":{"code":"INTERNAL_ERROR","message":"Lỗi máy chủ"}}`. Dữ liệu server không đổi.
- **Root cause:** `list_dishes`, dòng 146: `size = int(limit)` ném `ValueError` khi `limit` không phải số nguyên; chỉ `page` được đọc bằng `parse_id` (trả `None` để báo 422). Middleware `internal_error` bắt lỗi và đổi thành 500 JSON, nên không lộ traceback nhưng vẫn là 5xx do input của client.
- **Severity:** Major (5xx do client gửi sai, app mobile gặp thường xuyên – xem Problem Solving 3.4). **Priority:** High.
- **Fix:** `size = parse_id(limit)` và `if size is None or not 1 <= size <= 20`. **Regression:** toàn bộ REQ-01, REQ-02 và test never-5xx của REQ-12.

## DEF-02 – available sai khi stock = 0
- **Trace:** REQ-03; TC-035 `test_edge_seed_dish_without_stock_is_unavailable`, TC-036 `test_edge_available_flips_at_stock_boundary[0-False]`.
- **Reproduce:** `GET /dishes/8` (Nước cam, stock 0), hoặc STAFF tạo món `stock = 0` rồi GET.
- **Expected:** `available = false` (available = stock > 0). **Actual:** `200 {..., "stock": 0, "available": true}`.
- **Root cause:** `public()`, dòng 101: `"available": dish["stock"] >= 0` – luôn đúng vì stock không âm. (`GET /dishes?available=true` vẫn lọc đúng vì dùng `> 0` ở dòng khác, nên chỉ phát hiện được khi kiểm tra giá trị trường `available`.)
- **Severity:** Major (client hiển thị món hết hàng là còn hàng, sinh viên đặt rồi bị 409). **Priority:** High.
- **Fix:** `> 0`. **Regression:** REQ-02, REQ-03.

## DEF-03 – STUDENT xóa được món
- **Trace:** REQ-05; TC-065 `test_negative_student_gets_403_and_data_unchanged[DELETE]`.
- **Reproduce:** đăng nhập SV1; STAFF tạo món 11; `DELETE /dishes/11` với token SV1; sau đó `GET /dishes/11`.
- **Expected:** `403 FORBIDDEN`, món 11 vẫn còn. **Actual:** `204`, rồi `GET` trả `404` – món đã bị xóa.
- **Root cause:** `delete_dish`, dòng 212: `require(request)` thiếu tham số vai trò `"STAFF"` (POST và PATCH đều có). Vì vậy chỉ POST/PATCH bị chặn; test chỉ kiểm tra POST/PATCH sẽ không thấy.
- **Severity:** Critical (lỗi phân quyền, mất dữ liệu). **Priority:** Urgent.
- **Fix:** `require(request, "STAFF")`. **Regression:** REQ-05, REQ-07.

## DEF-04 – đơn bị từ chối vẫn trừ kho
- **Trace:** REQ-09; TC-156 `test_negative_partial_failure_deducts_nothing[ok_line_first]`, TC-158 `test_negative_unknown_dish_after_valid_line_deducts_nothing`.
- **Reproduce:** SV1 `POST /orders` với `items = [{món 1, 2}, {món 10, 5}]` (món 10 còn 2). Kho món 1 trước: 20.
- **Expected:** `409 OUT_OF_STOCK`, `dish_id = 10`, kho món 1 vẫn 20 và món 10 vẫn 2. **Actual:** `409` đúng, nhưng kho món 1 còn **18** (mất 2 phần). Cùng lỗi khi dòng sau là món không tồn tại (404).
- **Root cause:** `create_order`, dòng 258–260: vòng lặp vừa kiểm tra vừa trừ kho (`dish["stock"] -= ...`). Dòng đứng trước dòng lỗi đã bị trừ nhưng đơn không được tạo nên không có đơn nào để hủy và trả kho.
- **Severity:** Major (sai dữ liệu tồn kho, tích lũy). **Priority:** High.
- **Fix:** kiểm tra mọi dòng trước, chỉ trừ kho sau khi cả đơn hợp lệ. **Regression:** REQ-08, 09, 11.

## DEF-05 – SV2 hủy được đơn của SV1 (BOLA)
- **Trace:** REQ-11; TC-175 `test_negative_other_student_cancel_returns_403_and_order_unchanged`.
- **Reproduce:** SV1 `POST /orders` (id N); SV2 `POST /orders/N/cancel`; SV1 `GET /orders/N`.
- **Expected:** `403 FORBIDDEN`, đơn vẫn PENDING, kho vẫn bị trừ. **Actual:** `200`, đơn của SV1 thành `CANCELLED`, kho được trả lại.
- **Root cause:** `cancel_order`, dòng 293–298: dùng `find_order` (chỉ kiểm tra token, không kiểm tra chủ sở hữu); `get_order` có kiểm tra riêng nên chỉ GET an toàn, cancel thì không.
- **Severity:** Critical (Broken Object Level Authorization, OWASP API1). **Priority:** Urgent.
- **Fix:** thêm `if user["role"] != "STAFF" and order["student_id"] != user["id"]: return 403`, đặt TRƯỚC kiểm tra trạng thái 409. **Regression:** REQ-10, REQ-11, REQ-12.

## DEF-06 – PATCH status {} trên đơn DONE trả 500
- **Trace:** REQ-12; TC-186 `test_negative_missing_status_on_done_order_returns_409_not_5xx`.
- **Reproduce:** đơn đã chuyển PREPARING → DONE; STAFF `PATCH /orders/{id}/status` body `{}`.
- **Expected:** `409`, trạng thái vẫn DONE. **Actual:** `500 INTERNAL_ERROR`.
- **Root cause:** `change_status`, dòng 318–320: `NEXT_STATUS.get("DONE")` là `None` và `body.get("status")` cũng là `None` nên so sánh `!=` sai → không trả 409, chạy tiếp tới `body["status"]` → `KeyError`.
- **Severity:** Major (5xx từ input của client). **Priority:** Medium.
- **Fix:** `if order["status"] not in NEXT_STATUS or body.get("status") != NEXT_STATUS[order["status"]]`. **Regression:** REQ-12.

## DEF-07 – chữ số Unicode làm parse_id lỗi
- **Trace:** REQ-03, REQ-12; TC-209 `test_negative_client_mistakes_never_return_5xx[GET /dishes/%C2%B2]`.
- **Reproduce:** `GET /dishes/%C2%B2` (ký tự `²`).
- **Expected:** `422 INVALID_PARAM` (id không phải số). **Actual:** `500`.
- **Root cause:** `parse_id`, dòng 105: `raw.isdigit()` trả `True` cho `²` nhưng `int("²")` ném `ValueError`.
- **Severity:** Minor (hiếm gặp nhưng vẫn là 5xx). **Priority:** Low.
- **Fix:** `raw.isascii() and raw.isdigit()`. **Regression:** REQ-01, 03 và mọi endpoint dùng `parse_id`.
