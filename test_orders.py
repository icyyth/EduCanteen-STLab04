"""API test REQ-08 đến REQ-12: đặt món, tồn kho, quyền sở hữu đơn, trạng thái và hợp đồng chung."""
import re

import pytest
from jsonschema import validate

from conftest import check_error, is_json, stock_of
from schemas import ORDER


def line(dish_id, quantity=1):
    return {"dish_id": dish_id, "quantity": quantity}


@pytest.fixture
def dish_a(create_dish):
    """Món A: giá 25.000, tồn kho 10 (do test tự tạo nên expected tính được từ số đã biết)."""
    return create_dish(price=25_000, stock=10).json()


@pytest.fixture
def dish_b(create_dish):
    """Món B: giá 12.000, tồn kho 10."""
    return create_dish(price=12_000, stock=10).json()


class TestReq08CreateOrder:
    def test_positive_create_order_returns_201_pending_with_correct_totals(self, api, order, sv1_headers, dish_a, dish_b):
        r = order(sv1_headers, [line(dish_a["id"], 2), line(dish_b["id"], 1)])   # Act
        assert r.status_code == 201                                              # status
        assert is_json(r)                                                        # header
        body = r.json()
        assert re.fullmatch(rf"/orders/{body['id']}", r.headers["Location"])     # header: Location
        validate(body, ORDER)                                                    # schema
        assert body["status"] == "PENDING" and body["student_id"] == 1           # giá trị
        assert [(x["dish_id"], x["quantity"], x["unit_price"], x["line_total"]) for x in body["items"]] == \
               [(dish_a["id"], 2, 25_000, 50_000), (dish_b["id"], 1, 12_000, 12_000)]
        assert body["total"] == 62_000                                           # 2×25.000 + 1×12.000
        assert r.elapsed.total_seconds() < 0.5                                   # thời gian
        got = api.get(r.headers["Location"], headers=sv1_headers)                # State
        assert got.status_code == 200 and got.json() == body

    def test_positive_total_on_seed_dishes_uses_original_prices(self, order, sv1_headers):
        r = order(sv1_headers, [line(1, 2), line(6, 1)])        # cơm gà 35.000 × 2 + trà đào 15.000 = 85.000
        assert r.status_code == 201
        assert r.json()["total"] == 85_000
        assert [x["unit_price"] for x in r.json()["items"]] == [35_000, 15_000]

    @pytest.mark.parametrize("quantity", [1, 10])
    def test_edge_quantity_boundaries_are_accepted(self, order, sv1_headers, dish_a, quantity):
        r = order(sv1_headers, [line(dish_a["id"], quantity)])
        assert r.status_code == 201
        assert r.json()["items"][0]["line_total"] == quantity * 25_000
        assert r.json()["total"] == quantity * 25_000

    def test_edge_five_lines_is_the_maximum(self, order, sv1_headers):
        r = order(sv1_headers, [line(i) for i in (1, 2, 6, 7, 9)])     # 35.000+30.000+15.000+18.000+20.000
        assert r.status_code == 201
        assert len(r.json()["items"]) == 5 and r.json()["total"] == 118_000

    @pytest.mark.parametrize("make_items", [
        lambda d: [],
        lambda d: [line(d), line(1), line(2), line(3), line(4), line(5)],
        lambda d: [line(d, 0)],
        lambda d: [line(d, 11)],
        lambda d: [line(d, -1)],
        lambda d: [line(d, "2")],
        lambda d: [line(d, 1.5)],
        lambda d: [line(d), line(d)],
        lambda d: [{"dish_id": str(d), "quantity": 1}],
        lambda d: [line(0)],
        lambda d: [{"quantity": 1}],
        lambda d: "abc",
        lambda d: [1],
    ], ids=["empty", "six_lines", "qty_0", "qty_11", "qty_negative", "qty_string", "qty_float",
            "duplicate_dish", "dish_id_string", "dish_id_0", "missing_dish_id", "items_not_list", "line_not_object"])
    def test_negative_invalid_items_return_422_and_do_not_touch_stock(self, api, sv1_headers, dish_a, make_items):
        r = api.post("/orders", json={"items": make_items(dish_a["id"])}, headers=sv1_headers)
        check_error(r, 422)
        assert stock_of(api, dish_a["id"]) == 10

    def test_negative_missing_items_returns_422(self, api, sv1_headers):
        check_error(api.post("/orders", json={}, headers=sv1_headers), 422)

    def test_negative_unknown_dish_returns_404(self, api, sv1_headers):
        r = api.post("/orders", json={"items": [line(999_999)]}, headers=sv1_headers)
        check_error(r, 404, "DISH_NOT_FOUND")

    def test_negative_validation_comes_before_dish_lookup(self, api, sv1_headers):
        r = api.post("/orders", json={"items": [line(999_999, 0)]}, headers=sv1_headers)   # 422 trước 404
        check_error(r, 422)

    def test_negative_no_token_returns_401(self, api, dish_a):
        r = api.post("/orders", json={"items": [line(dish_a["id"])]})
        check_error(r, 401, "UNAUTHORIZED")

    def test_negative_staff_cannot_place_order_returns_403(self, api, staff_headers, dish_a):
        r = api.post("/orders", json={"items": [line(dish_a["id"])]}, headers=staff_headers)
        check_error(r, 403, "FORBIDDEN")
        assert stock_of(api, dish_a["id"]) == 10

    def test_negative_malformed_json_returns_400(self, api, sv1_headers):
        r = api.post("/orders", data=b'{"items": [', headers={**sv1_headers, "Content-Type": "application/json"})
        check_error(r, 400)


class TestReq09Stock:
    @pytest.mark.parametrize("quantity", [1, 3, 10])
    def test_positive_order_deducts_exact_quantity(self, api, order, sv1_headers, dish_a, quantity):
        assert stock_of(api, dish_a["id"]) == 10                                  # Arrange
        assert order(sv1_headers, [line(dish_a["id"], quantity)]).status_code == 201   # Act
        assert stock_of(api, dish_a["id"]) == 10 - quantity                       # Assert: GET lại kho

    def test_positive_multi_line_order_deducts_every_dish(self, api, order, sv1_headers, dish_a, dish_b):
        assert order(sv1_headers, [line(dish_a["id"], 2), line(dish_b["id"], 3)]).status_code == 201
        assert (stock_of(api, dish_a["id"]), stock_of(api, dish_b["id"])) == (8, 7)

    def test_edge_ordering_exactly_the_remaining_stock_succeeds(self, api, order, sv1_headers, create_dish):
        dish = create_dish(stock=3).json()
        assert order(sv1_headers, [line(dish["id"], 3)]).status_code == 201
        assert stock_of(api, dish["id"]) == 0

    @pytest.mark.parametrize("stock, quantity", [(0, 1), (1, 2), (5, 6), (9, 10)])
    def test_negative_over_stock_returns_409_with_dish_id(self, api, sv1_headers, create_dish, stock, quantity):
        dish = create_dish(stock=stock).json()
        r = api.post("/orders", json={"items": [line(dish["id"], quantity)]}, headers=sv1_headers)
        err = check_error(r, 409, "OUT_OF_STOCK")
        assert err["dish_id"] == dish["id"]
        assert stock_of(api, dish["id"]) == stock                                 # kho không đổi

    @pytest.mark.parametrize("short_first", [False, True], ids=["ok_line_first", "short_line_first"])
    def test_negative_partial_failure_deducts_nothing(self, api, sv1_headers, create_dish, short_first):
        ok_dish, short_dish = create_dish(stock=10).json(), create_dish(stock=1).json()
        lines = [line(ok_dish["id"], 2), line(short_dish["id"], 5)]
        r = api.post("/orders", json={"items": lines[::-1] if short_first else lines}, headers=sv1_headers)
        err = check_error(r, 409, "OUT_OF_STOCK")
        assert err["dish_id"] == short_dish["id"]
        assert stock_of(api, ok_dish["id"]) == 10                                 # món đủ hàng cũng không bị trừ
        assert stock_of(api, short_dish["id"]) == 1

    def test_negative_unknown_dish_after_valid_line_deducts_nothing(self, api, sv1_headers, dish_a):
        r = api.post("/orders", json={"items": [line(dish_a["id"], 2), line(999_999)]}, headers=sv1_headers)
        check_error(r, 404, "DISH_NOT_FOUND")
        assert stock_of(api, dish_a["id"]) == 10

    def test_edge_second_order_fails_when_first_took_most_stock(self, api, order, sv1_headers, sv2_headers, create_dish):
        dish = create_dish(stock=4).json()
        assert order(sv1_headers, [line(dish["id"], 3)]).status_code == 201
        r = api.post("/orders", json={"items": [line(dish["id"], 2)]}, headers=sv2_headers)
        check_error(r, 409, "OUT_OF_STOCK")
        assert stock_of(api, dish["id"]) == 1


@pytest.fixture
def sv1_order(order, sv1_headers, dish_a):
    """Đơn PENDING của SV1: 4 phần món A (kho còn 6)."""
    r = order(sv1_headers, [line(dish_a["id"], 4)])
    assert r.status_code == 201, r.text
    return r.json()


class TestReq10OrderOwnership:
    def test_positive_owner_can_view_own_order(self, api, sv1_headers, sv1_order):
        r = api.get(f"/orders/{sv1_order['id']}", headers=sv1_headers)
        assert r.status_code == 200 and is_json(r)
        validate(r.json(), ORDER)
        assert r.json() == sv1_order

    def test_positive_staff_can_view_any_order(self, api, staff_headers, sv1_order):
        r = api.get(f"/orders/{sv1_order['id']}", headers=staff_headers)
        assert r.status_code == 200 and r.json()["id"] == sv1_order["id"]

    def test_positive_second_student_owns_own_order(self, api, order, sv2_headers, dish_a):
        placed = order(sv2_headers, [line(dish_a["id"])]).json()
        r = api.get(f"/orders/{placed['id']}", headers=sv2_headers)
        assert r.status_code == 200 and r.json()["student_id"] == 2

    def test_negative_other_student_gets_403_and_no_order_data(self, api, sv2_headers, sv1_order):
        r = api.get(f"/orders/{sv1_order['id']}", headers=sv2_headers)
        check_error(r, 403, "FORBIDDEN")
        assert "items" not in r.json() and "total" not in r.json()

    def test_negative_first_student_cannot_view_second_students_order_403(self, api, order, sv1_headers, sv2_headers, dish_a):
        placed = order(sv2_headers, [line(dish_a["id"])]).json()
        check_error(api.get(f"/orders/{placed['id']}", headers=sv1_headers), 403, "FORBIDDEN")

    @pytest.mark.parametrize("auth", [{}, {"Authorization": "Bearer token-sai"}], ids=["no_token", "bad_token"])
    def test_negative_missing_or_invalid_token_returns_401(self, api, sv1_order, auth):
        r = api.get(f"/orders/{sv1_order['id']}", headers=auth)
        check_error(r, 401, "UNAUTHORIZED")

    @pytest.mark.parametrize("who", ["sv1_headers", "staff_headers"])
    def test_negative_unknown_order_returns_404(self, api, request, who):
        r = api.get("/orders/999999", headers=request.getfixturevalue(who))
        check_error(r, 404, "ORDER_NOT_FOUND")


class TestReq11Cancel:
    def test_positive_owner_cancel_returns_200_cancelled_and_restores_stock(self, api, sv1_headers, sv1_order, dish_a):
        assert stock_of(api, dish_a["id"]) == 6                                   # Arrange: kho đã bị trừ 4
        r = api.post(f"/orders/{sv1_order['id']}/cancel", headers=sv1_headers)    # Act
        assert r.status_code == 200 and is_json(r)
        validate(r.json(), ORDER)
        assert r.json()["status"] == "CANCELLED"
        assert stock_of(api, dish_a["id"]) == 10                                  # Assert: kho trả lại đủ
        assert api.get(f"/orders/{sv1_order['id']}", headers=sv1_headers).json()["status"] == "CANCELLED"

    def test_positive_staff_can_cancel_pending_order(self, api, staff_headers, sv1_order, dish_a):
        r = api.post(f"/orders/{sv1_order['id']}/cancel", headers=staff_headers)
        assert r.status_code == 200 and r.json()["status"] == "CANCELLED"
        assert stock_of(api, dish_a["id"]) == 10

    def test_edge_cancel_multi_line_order_restores_every_line(self, api, order, sv1_headers, dish_a, dish_b):
        placed = order(sv1_headers, [line(dish_a["id"], 2), line(dish_b["id"], 5)]).json()
        assert (stock_of(api, dish_a["id"]), stock_of(api, dish_b["id"])) == (8, 5)
        assert api.post(f"/orders/{placed['id']}/cancel", headers=sv1_headers).status_code == 200
        assert (stock_of(api, dish_a["id"]), stock_of(api, dish_b["id"])) == (10, 10)

    def test_negative_cancel_twice_returns_409_and_stock_restored_once(self, api, sv1_headers, sv1_order, dish_a):
        assert api.post(f"/orders/{sv1_order['id']}/cancel", headers=sv1_headers).status_code == 200
        r = api.post(f"/orders/{sv1_order['id']}/cancel", headers=sv1_headers)
        check_error(r, 409)
        assert stock_of(api, dish_a["id"]) == 10                                  # không cộng lần hai (không thành 14)

    @pytest.mark.parametrize("state", ["PREPARING", "DONE"])
    def test_negative_cancel_non_pending_order_returns_409(self, api, sv1_headers, staff_headers, sv1_order, dish_a, state):
        for step in ("PREPARING", "DONE")[: ("PREPARING", "DONE").index(state) + 1]:
            assert api.patch(f"/orders/{sv1_order['id']}/status", json={"status": step}, headers=staff_headers).status_code == 200
        r = api.post(f"/orders/{sv1_order['id']}/cancel", headers=sv1_headers)
        check_error(r, 409)
        assert api.get(f"/orders/{sv1_order['id']}", headers=sv1_headers).json()["status"] == state
        assert stock_of(api, dish_a["id"]) == 6                                   # kho không được trả lại

    def test_negative_other_student_cancel_returns_403_and_order_unchanged(self, api, sv1_headers, sv2_headers, sv1_order, dish_a):
        r = api.post(f"/orders/{sv1_order['id']}/cancel", headers=sv2_headers)
        check_error(r, 403, "FORBIDDEN")
        assert api.get(f"/orders/{sv1_order['id']}", headers=sv1_headers).json()["status"] == "PENDING"
        assert stock_of(api, dish_a["id"]) == 6

    def test_negative_cancel_without_token_returns_401(self, api, sv1_order):
        check_error(api.post(f"/orders/{sv1_order['id']}/cancel"), 401, "UNAUTHORIZED")

    def test_negative_cancel_unknown_order_returns_404(self, api, sv1_headers):
        check_error(api.post("/orders/999999/cancel", headers=sv1_headers), 404, "ORDER_NOT_FOUND")


def status_of(api, headers, order_id):
    return api.get(f"/orders/{order_id}", headers=headers).json()["status"]


@pytest.fixture
def done_order(api, staff_headers, sv1_order):
    for step in ("PREPARING", "DONE"):
        assert api.patch(f"/orders/{sv1_order['id']}/status", json={"status": step}, headers=staff_headers).status_code == 200
    return sv1_order


NEVER_5XX = [
    ("GET", "/dishes?limit=abc", None, None),
    ("GET", "/dishes?limit=", None, None),
    ("GET", "/dishes?limit=1.5", None, None),
    ("GET", "/dishes?page=abc&limit=xyz", None, None),
    ("GET", "/dishes/%C2%B2", None, None),                                   # "²": isdigit() đúng nhưng không phải số nguyên
    ("GET", "/dishes/abc", None, None),
    ("GET", "/orders/abc", "sv1_headers", None),
    ("POST", "/auth/login", None, b"{bad json"),
    ("POST", "/orders", "sv1_headers", b"[]"),
    ("POST", "/orders", "sv1_headers", b'{"items": "abc"}'),
    ("PATCH", "/dishes/9999", "staff_headers", b'{"price": "abc"}'),
    ("PATCH", "/orders/999999/status", "staff_headers", b"{}"),
]


class TestReq12StatusAndContract:
    def test_positive_status_flow_pending_preparing_done(self, api, staff_headers, sv1_headers, sv1_order):
        path = f"/orders/{sv1_order['id']}/status"
        r1 = api.patch(path, json={"status": "PREPARING"}, headers=staff_headers)
        assert r1.status_code == 200 and is_json(r1)
        validate(r1.json(), ORDER)
        assert r1.json()["status"] == "PREPARING"
        r2 = api.patch(path, json={"status": "DONE"}, headers=staff_headers)
        assert r2.status_code == 200 and r2.json()["status"] == "DONE"
        assert status_of(api, sv1_headers, sv1_order["id"]) == "DONE"             # State

    @pytest.mark.parametrize("target", ["DONE", "PENDING", "CANCELLED"])
    def test_negative_wrong_step_from_pending_returns_409(self, api, staff_headers, sv1_headers, sv1_order, target):
        r = api.patch(f"/orders/{sv1_order['id']}/status", json={"status": target}, headers=staff_headers)
        check_error(r, 409)
        assert status_of(api, sv1_headers, sv1_order["id"]) == "PENDING"

    @pytest.mark.parametrize("advance, target", [
        (["PREPARING"], "PENDING"), (["PREPARING"], "PREPARING"),
        (["PREPARING", "DONE"], "PREPARING"), (["PREPARING", "DONE"], "DONE"),
    ], ids=["back_to_pending", "repeat_preparing", "back_to_preparing", "repeat_done"])
    def test_negative_backward_or_repeated_step_returns_409(self, api, staff_headers, sv1_headers, sv1_order, advance, target):
        path = f"/orders/{sv1_order['id']}/status"
        for step in advance:
            assert api.patch(path, json={"status": step}, headers=staff_headers).status_code == 200
        r = api.patch(path, json={"status": target}, headers=staff_headers)
        check_error(r, 409)
        assert status_of(api, sv1_headers, sv1_order["id"]) == advance[-1]

    def test_negative_missing_status_on_done_order_returns_409_not_5xx(self, api, staff_headers, sv1_headers, done_order):
        r = api.patch(f"/orders/{done_order['id']}/status", json={}, headers=staff_headers)
        check_error(r, 409)
        assert status_of(api, sv1_headers, done_order["id"]) == "DONE"

    def test_negative_student_cannot_change_status_returns_403(self, api, sv1_headers, sv1_order):
        r = api.patch(f"/orders/{sv1_order['id']}/status", json={"status": "PREPARING"}, headers=sv1_headers)
        check_error(r, 403, "FORBIDDEN")
        assert status_of(api, sv1_headers, sv1_order["id"]) == "PENDING"

    def test_negative_change_status_without_token_returns_401(self, api, sv1_order):
        r = api.patch(f"/orders/{sv1_order['id']}/status", json={"status": "PREPARING"})
        check_error(r, 401, "UNAUTHORIZED")

    def test_negative_change_status_of_unknown_order_returns_404(self, api, staff_headers):
        r = api.patch("/orders/999999/status", json={"status": "PREPARING"}, headers=staff_headers)
        check_error(r, 404, "ORDER_NOT_FOUND")

    @pytest.mark.parametrize("path", ["/dishes", "/dishes/1", "/dishes/9999", "/orders/1", "/dishes?limit=0"])
    def test_positive_every_response_is_json(self, api, path):
        r = api.get(path)
        assert is_json(r)
        r.json()                                                                  # parse được, không phải HTML/text

    def test_positive_login_error_response_is_json(self, api):
        r = api.post("/auth/login", json={"email": "x@edu.vn", "password": "y"})
        assert is_json(r) and "error" in r.json()

    @pytest.mark.parametrize("method, path", [("GET", "/dishes"), ("GET", "/dishes/1"), ("GET", "/dishes?category=RICE"),
                                              ("GET", "/dishes/9999")])
    def test_edge_response_time_under_500_ms(self, api, method, path):
        assert api.request(method, path).elapsed.total_seconds() < 0.5

    def test_edge_login_and_create_order_under_500_ms(self, api, order, sv1_headers, dish_a):
        login = api.post("/auth/login", json={"email": "x@edu.vn", "password": "y"})
        placed = order(sv1_headers, [line(dish_a["id"])])
        assert login.elapsed.total_seconds() < 0.5 and placed.elapsed.total_seconds() < 0.5

    @pytest.mark.parametrize("path", ["/dishes/9999", "/dishes?category=PIZZA", "/dishes?page=0", "/orders/999999"])
    def test_negative_error_body_does_not_leak_traceback(self, api, sv1_headers, path):
        r = api.get(path, headers=sv1_headers)
        assert r.status_code >= 400
        for marker in ("Traceback", 'File "', ".py", "Exception"):
            assert marker not in r.text

    @pytest.mark.parametrize("method, path, who, raw", NEVER_5XX,
                             ids=[f"{m} {p}" for m, p, _, _ in NEVER_5XX])
    def test_negative_client_mistakes_never_return_5xx(self, api, request, method, path, who, raw):
        headers = dict(request.getfixturevalue(who)) if who else {}
        if raw is not None:
            headers["Content-Type"] = "application/json"
        r = api.request(method, path, data=raw, headers=headers)
        assert r.status_code < 500, f"{method} {path} -> {r.status_code}: {r.text[:120]}"
        assert 400 <= r.status_code < 500
        assert is_json(r)
        for marker in ("Traceback", 'File "', ".py"):
            assert marker not in r.text
