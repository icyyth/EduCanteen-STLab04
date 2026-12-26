"""Bảng test data của 12 REQ (STEP 2): request, expected, cách suy ra từ requirement, lớp assertion."""
import pandas as pd

COLUMNS = ["REQ", "Loại", "Request (tài khoản)", "Expected", "Suy ra từ requirement", "Assertion"]
ROWS = [
    ("REQ-01", "positive", "GET /dishes (ẩn danh)", "200; 5 món; page 1, limit 5, total 10, total_pages 2", "Mặc định limit 5; đề nêu 10 món gốc", "status, header, giá trị, schema, thời gian"),
    ("REQ-01", "edge", "GET /dishes?limit=1 / limit=20", "200; limit 1 → total_pages 10; limit 20 → 10 món, total_pages 1", "Hai mép của khoảng 1–20", "status, schema, giá trị"),
    ("REQ-01", "edge", "GET /dishes?limit=3,4,7,10", "total_pages = 4, 3, 2, 1", "total_pages = ceil(total/limit)", "giá trị"),
    ("REQ-01", "negative", "page = 0, -1, abc, rỗng", "422 INVALID_PARAM, field page", "page phải ≥ 1 và là số", "status, giá trị, schema ERROR"),
    ("REQ-01", "negative", "limit = 0, 21, -5, abc, rỗng, 1.5", "422 INVALID_PARAM, field limit", "limit 1–20 và là số nguyên", "status, giá trị, schema ERROR"),
    ("REQ-02", "positive", "GET /dishes?category=RICE|NOODLE|DRINK|SNACK&limit=20", "total 2 / 3 / 3 / 2, mọi món đúng loại", "Đếm từ dữ liệu gốc", "status, giá trị, schema"),
    ("REQ-02", "edge", "category=rice, Rice, nOoDlE, drink", "200, kết quả như viết hoa", "Không phân biệt hoa thường", "status, giá trị"),
    ("REQ-02", "positive", "available=true (và kèm category=DRINK)", "9 món; không có món 8; DRINK → id 6, 7", "Chỉ món còn hàng (stock > 0)", "giá trị"),
    ("REQ-02", "negative", "category = PIZZA, 123, r1ce", "422 INVALID_PARAM, field category", "Loại lạ → 422", "status, giá trị"),
    ("REQ-03", "positive", "GET /dishes/1; /dishes/10", "200; đúng 6 trường theo dữ liệu gốc; available true", "available = (stock > 0)", "status, header, schema DISH, giá trị"),
    ("REQ-03", "edge", "GET /dishes/8 (stock 0); món tự tạo stock 0 và 1", "available false; false/true", "Biên của stock > 0", "giá trị"),
    ("REQ-03", "negative", "id 9999, 0 / abc, 1.5, -1", "404 DISH_NOT_FOUND / 422 INVALID_PARAM field id", "Không có → 404; không phải số → 422", "status, giá trị, schema ERROR"),
    ("REQ-04", "positive", "POST /auth/login (STAFF, SV1, SV2)", "200, access_token, role STAFF/STUDENT/STUDENT", "Đúng → 200 + token", "status, schema LOGIN, giá trị"),
    ("REQ-04", "negative", "Sai mật khẩu; email không tồn tại", "401 INVALID_CREDENTIALS", "Sai → 401", "status, giá trị"),
    ("REQ-04", "negative", "Body {}, thiếu password, email là số, password null", "422 (kèm field)", "Thiếu / sai kiểu → 422", "status, giá trị, schema ERROR"),
    ("REQ-04", "negative", "SV3: sai ×2, đúng, sai ×3, rồi ĐÚNG mật khẩu", "401, 401, 200, 401 ×3, rồi 429 (không có token)", "Sai 3 lần liên tiếp → 429; lần 4 đúng vẫn bị chặn", "status, giá trị"),
    ("REQ-05", "auth", "POST/PATCH/DELETE /dishes không token, token sai, scheme Basic", "401 UNAUTHORIZED (9 tổ hợp)", "Thiếu/sai token → 401", "status, schema ERROR"),
    ("REQ-05", "auth", "POST/PATCH/DELETE /dishes bằng SV1", "403 FORBIDDEN; GET lại: món không đổi, total không đổi", "STUDENT → 403 và dữ liệu không đổi", "status, state"),
    ("REQ-06", "positive", "POST /dishes (STAFF) giá 12.000, stock 5", "201, Location /dishes/{id}, GET lại thấy món", "Dữ liệu hợp lệ", "status, header, schema, giá trị, state, thời gian"),
    ("REQ-06", "edge", "price 1.000 / 200.000; stock 0 / 500; name 2 / 60 ký tự; 4 category", "201", "Hai mép của từng khoảng", "status, giá trị"),
    ("REQ-06", "negative", "price 999, 1.500, 201.000, 0, \"25000\", 25000.5", "422, field price", "Ngoài khoảng; không chia hết 1.000; sai kiểu", "status, giá trị"),
    ("REQ-06", "negative", "stock -1, 501, \"5\", 2.5; name 1/61 ký tự, rỗng, số; category PIZZA, null; thiếu từng trường", "422, field tương ứng; total món không đổi", "Quy tắc từng trường", "status, giá trị, state"),
    ("REQ-06", "negative", "name trùng (y nguyên / HOA / thường; 'cơm gà xối mỡ')", "409 DUPLICATE_NAME", "Trùng tên không phân biệt hoa thường", "status, giá trị"),
    ("REQ-06", "negative", "JSON hỏng ×4; Content-Type text/plain", "400 / 415", "JSON hỏng → 400; bảng endpoint có 415", "status, schema ERROR"),
    ("REQ-07", "positive", "PATCH {price: 30000}; PATCH từng trường", "200; chỉ trường đó đổi; GET lại khớp", "Sửa một phần", "status, schema, giá trị, state"),
    ("REQ-07", "negative", "PATCH price 999/1500, stock 501/-1, name 1 ký tự, category PIZZA; id 9999", "422 field / 404 DISH_NOT_FOUND; món không đổi", "Quy tắc như POST; không có → 404", "status, state"),
    ("REQ-07", "positive", "DELETE món rồi GET", "204 body rỗng; GET → 404", "DELETE → 204 rồi GET → 404", "status, state"),
    ("REQ-07", "negative", "DELETE món đang nằm trong đơn PENDING", "409 DISH_IN_USE; món vẫn còn", "Món trong đơn PENDING → 409", "status, state"),
    ("REQ-07", "edge", "DELETE món có đơn CANCELLED / PREPARING", "204", "Chỉ đơn PENDING mới chặn", "status"),
    ("REQ-08", "positive", "POST /orders (SV1): 2×món A 25.000 + 1×món B 12.000", "201 PENDING, Location, total 62.000, line_total 50.000/12.000", "line_total = quantity × unit_price; total = tổng", "status, header, schema ORDER, giá trị, state"),
    ("REQ-08", "positive", "SV1 đặt 2×món 1 + 1×món 6 (dữ liệu gốc)", "total 85.000 (35.000×2 + 15.000)", "Expected tính từ bảng giá gốc, không từ response", "giá trị"),
    ("REQ-08", "edge", "quantity 1 và 10; 5 dòng", "201; total đúng (118.000 với 5 dòng)", "Mép 1–10 và 1–5 dòng", "status, giá trị"),
    ("REQ-08", "negative", "items rỗng, 6 dòng, quantity 0/11/-1/\"2\"/1.5, trùng món, dish_id chuỗi/0, thiếu, không phải list/object", "422; tồn kho không đổi", "Quy tắc items", "status, state"),
    ("REQ-08", "auth", "STAFF đặt món; không token; món không tồn tại; JSON hỏng", "403 / 401 / 404 / 400", "Thứ tự kiểm tra 401→403→400→422→404", "status, schema ERROR"),
    ("REQ-09", "positive", "Món tồn 10, đặt 1 / 3 / 10; đơn 2 dòng", "GET lại kho: 9 / 7 / 0; (8, 7)", "Đặt món trừ đúng tồn kho", "state"),
    ("REQ-09", "negative", "(stock, quantity) = (0,1), (1,2), (5,6), (9,10)", "409 OUT_OF_STOCK + dish_id; kho không đổi", "Vượt tồn kho → 409", "status, giá trị, state"),
    ("REQ-09", "negative", "Đơn 2 dòng: dòng đủ hàng + dòng thiếu hàng (cả hai thứ tự); dòng hợp lệ + món không tồn tại", "409 / 404; kho CẢ HAI món không đổi", "KHÔNG trừ kho món nào trong đơn", "state"),
    ("REQ-10", "positive", "Chủ đơn / STAFF GET /orders/{id}", "200, body khớp đơn đã tạo", "Chủ đơn và STAFF xem được", "status, schema, giá trị"),
    ("REQ-10", "auth", "SV2 xem đơn SV1 (và ngược lại)", "403 FORBIDDEN, không lộ items/total", "SV khác → 403 (BOLA)", "status, giá trị"),
    ("REQ-10", "auth", "Không token / token sai; đơn 999999", "401 / 404 ORDER_NOT_FOUND", "Không token → 401; không có → 404", "status"),
    ("REQ-11", "positive", "SV1 hủy đơn PENDING (món tồn 10, đặt 4); STAFF hủy", "200 CANCELLED; kho về 10", "Hủy trả lại kho", "status, schema, state"),
    ("REQ-11", "negative", "Hủy lần 2; hủy đơn PREPARING / DONE", "409; kho không đổi", "Không còn PENDING → 409", "status, state"),
    ("REQ-11", "auth", "SV2 hủy đơn SV1; không token; đơn 999999", "403 (đơn vẫn PENDING, kho vẫn bị trừ) / 401 / 404", "SV khác → 403", "status, state"),
    ("REQ-12", "positive", "STAFF PATCH status PREPARING rồi DONE", "200 mỗi bước; GET lại = DONE", "PENDING → PREPARING → DONE", "status, schema, state"),
    ("REQ-12", "negative", "PENDING→DONE/PENDING/CANCELLED; PREPARING→PENDING/PREPARING; DONE→PREPARING/DONE; DONE + body {}", "409; trạng thái không đổi", "Sai bước → 409; không 5xx", "status, state"),
    ("REQ-12", "auth", "SV1 đổi trạng thái; không token; đơn 999999", "403 / 401 / 404", "Chỉ STAFF", "status"),
    ("REQ-12", "edge", "GET /dishes, /dishes/1, ?category, /dishes/9999; login; POST /orders", "Mỗi response < 500 ms", "Thời gian < 500 ms", "thời gian"),
    ("REQ-12", "negative", "12 request sai (limit=abc, limit rỗng, 1.5, /dishes/², JSON hỏng, body [], PATCH {} ...)", "Luôn 4xx, JSON, không traceback", "Client gửi sai không bao giờ nhận 5xx", "status, header, giá trị"),
]


def test_data_table():
    return pd.DataFrame(ROWS, columns=COLUMNS)


if __name__ == "__main__":
    df = test_data_table()
    df.to_csv("docs/test_data.csv", index=False, encoding="utf-8-sig")
    print(len(df), "dòng;", df.REQ.nunique(), "REQ")
