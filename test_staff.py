"""API test REQ-04 đến REQ-07: đăng nhập, phân quyền STAFF, tạo/sửa/xóa món."""
import re

import pytest
from jsonschema import validate

from conftest import account, check_error, dish_payload, is_json, stock_of
from schemas import DISH, LOGIN


class TestReq04Login:
    @pytest.mark.parametrize("role, expected_role", [("STAFF", "STAFF"), ("SV1", "STUDENT"), ("SV2", "STUDENT")])
    def test_positive_login_returns_token_and_role(self, api, role, expected_role):
        r = api.post("/auth/login", json=account(role))
        assert r.status_code == 200 and is_json(r)
        body = r.json()
        validate(body, LOGIN)
        assert body["role"] == expected_role

    def test_negative_wrong_password_returns_401(self, api):
        r = api.post("/auth/login", json={**account("SV1"), "password": "sai"})
        assert r.status_code == 401
        assert r.json()["error"]["code"] == "INVALID_CREDENTIALS"

    def test_negative_unknown_email_returns_401(self, api):
        r = api.post("/auth/login", json={"email": "khong.ton.tai@edu.vn", "password": "Abc@12345"})
        check_error(r, 401, "INVALID_CREDENTIALS")

    @pytest.mark.parametrize("body, field", [
        ({}, "email"),
        ({"password": "x"}, "email"),
        ({"email": "sv01@edu.vn"}, "password"),
        ({"email": 123, "password": "x"}, "email"),
        ({"email": "sv01@edu.vn", "password": None}, "password"),
    ])
    def test_negative_missing_or_wrong_type_field_returns_422(self, api, body, field):
        r = api.post("/auth/login", json=body)
        check_error(r, 422, field=field)

    def test_negative_lockout_after_3_wrong_passwords_returns_429(self, api):
        """SV3 dành riêng cho test này: khóa là trạng thái trên server, chỉ bật lại API mới mở khóa."""
        sv3 = account("SV3")
        # Arrange: 2 lần sai rồi 1 lần đúng -> bộ đếm phải về 0
        assert [api.post("/auth/login", json={**sv3, "password": "sai"}).status_code for _ in range(2)] == [401, 401]
        assert api.post("/auth/login", json=sv3).status_code == 200
        # Act: 3 lần sai liên tiếp
        wrong = [api.post("/auth/login", json={**sv3, "password": "sai"}).status_code for _ in range(3)]
        assert wrong == [401, 401, 401]
        r = api.post("/auth/login", json=sv3)                         # lần 4: ĐÚNG mật khẩu
        # Assert
        assert r.status_code == 429
        assert is_json(r) and "access_token" not in r.json()
        assert api.post("/auth/login", json={**sv3, "password": "sai"}).status_code == 429


@pytest.fixture
def dish_attack(api, new_dish):
    """Request vi phạm quyền cho từng method, nhắm vào món vừa tạo (không đụng dữ liệu gốc)."""
    return {
        "POST": ("/dishes", dish_payload()),
        "PATCH": (f"/dishes/{new_dish['id']}", {"price": 99_000, "stock": 0}),
        "DELETE": (f"/dishes/{new_dish['id']}", None),
    }


class TestReq05StaffOnly:
    @pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
    @pytest.mark.parametrize("auth", [{}, {"Authorization": "Bearer token-sai"}, {"Authorization": "Basic dXNlcjpwYXNz"}],
                             ids=["no_token", "bad_token", "wrong_scheme"])
    def test_negative_missing_or_invalid_token_returns_401(self, api, dish_attack, method, auth):
        path, body = dish_attack[method]
        r = api.request(method, path, json=body, headers=auth)
        check_error(r, 401, "UNAUTHORIZED")

    @pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
    def test_negative_student_gets_403_and_data_unchanged(self, api, new_dish, dish_attack, sv1_headers, method):
        path, body = dish_attack[method]
        total_before = api.get("/dishes", params={"limit": 20}).json()["total"]
        r = api.request(method, path, json=body, headers=sv1_headers)          # Act: STUDENT thao tác
        check_error(r, 403, "FORBIDDEN")
        after = api.get(f"/dishes/{new_dish['id']}")                            # State: GET lại dữ liệu trên server
        assert after.status_code == 200
        assert after.json() == new_dish                                         # món không bị sửa/xóa
        assert api.get("/dishes", params={"limit": 20}).json()["total"] == total_before   # POST không tạo thêm món


class TestReq06CreateDish:
    def test_positive_create_dish_returns_201_location_and_persists(self, api, create_dish):
        payload = dish_payload(name="Chè đậu xanh " + "QA", category="DRINK", price=12_000, stock=5)
        r = create_dish(**payload)                                              # Act
        assert r.status_code == 201                                             # status
        assert is_json(r)                                                       # header: Content-Type
        body = r.json()
        assert re.fullmatch(rf"/dishes/{body['id']}", r.headers["Location"])    # header: Location
        validate(body, DISH)                                                    # schema
        assert {k: body[k] for k in payload} == payload and body["available"] is True   # giá trị
        got = api.get(r.headers["Location"])                                    # State: GET lại theo Location
        assert got.status_code == 200 and got.json() == body
        assert r.elapsed.total_seconds() < 0.5                                  # thời gian

    @pytest.mark.parametrize("field, value", [
        ("price", 1_000), ("price", 200_000), ("stock", 0), ("stock", 500),
        ("name", "Zq"), ("name", "N" * 60),
    ], ids=["price_min", "price_max", "stock_min", "stock_max", "name_len_2", "name_len_60"])
    def test_edge_valid_boundaries_are_accepted(self, create_dish, field, value):
        r = create_dish(**{field: value})
        assert r.status_code == 201, r.text
        assert r.json()[field] == value

    @pytest.mark.parametrize("category", ["RICE", "NOODLE", "DRINK", "SNACK"])
    def test_positive_every_category_is_accepted(self, create_dish, category):
        r = create_dish(category=category)
        assert r.status_code == 201 and r.json()["category"] == category

    @pytest.mark.parametrize("field, value", [
        ("price", 999), ("price", 1_500), ("price", 201_000), ("price", 0), ("price", "25000"), ("price", 25_000.5),
        ("stock", -1), ("stock", 501), ("stock", "5"), ("stock", 2.5),
        ("name", "a"), ("name", "N" * 61), ("name", ""), ("name", 123),
        ("category", "PIZZA"), ("category", None),
    ])
    def test_negative_invalid_value_returns_422_with_field(self, api, create_dish, staff_headers, field, value):
        total_before = api.get("/dishes", params={"limit": 20}).json()["total"]
        r = create_dish(**{field: value})
        check_error(r, 422, field=field)
        assert api.get("/dishes", params={"limit": 20}).json()["total"] == total_before   # không tạo món

    @pytest.mark.parametrize("field", ["name", "category", "price", "stock"])
    def test_negative_missing_field_returns_422_with_field(self, api, staff_headers, field):
        payload = dish_payload()
        del payload[field]
        r = api.post("/dishes", json=payload, headers=staff_headers)
        check_error(r, 422, field=field)

    @pytest.mark.parametrize("variant", ["same", "upper", "lower"])
    def test_negative_duplicate_name_returns_409_case_insensitive(self, api, create_dish, new_dish, variant):
        name = {"same": new_dish["name"], "upper": new_dish["name"].upper(), "lower": new_dish["name"].lower()}[variant]
        r = create_dish(name=name)
        check_error(r, 409, "DUPLICATE_NAME")

    def test_negative_duplicate_of_seed_dish_name_returns_409(self, create_dish):
        r = create_dish(name="cơm gà xối mỡ")                       # ví dụ trong đề: khác hoa thường vẫn trùng
        check_error(r, 409)

    @pytest.mark.parametrize("raw", ['{"name": "x"', "not json", "{'name': 'x'}", "[]"])
    def test_negative_malformed_json_returns_400(self, api, staff_headers, raw):
        r = api.post("/dishes", data=raw.encode(), headers={**staff_headers, "Content-Type": "application/json"})
        check_error(r, 400)

    def test_negative_non_json_content_type_returns_415(self, api, staff_headers):
        r = api.post("/dishes", data="name=abc", headers={**staff_headers, "Content-Type": "text/plain"})
        check_error(r, 415)


class TestReq07UpdateDeleteDish:
    def test_positive_patch_changes_only_given_field(self, api, new_dish, staff_headers):
        r = api.patch(f"/dishes/{new_dish['id']}", json={"price": 30_000}, headers=staff_headers)
        assert r.status_code == 200 and is_json(r)
        validate(r.json(), DISH)
        expected = {**new_dish, "price": 30_000}
        assert r.json() == expected
        assert api.get(f"/dishes/{new_dish['id']}").json() == expected            # State: server đã lưu

    @pytest.mark.parametrize("field, value", [("name", "Tên đã đổi QA"), ("category", "DRINK"), ("stock", 0), ("stock", 7)])
    def test_positive_patch_each_field(self, api, new_dish, staff_headers, field, value):
        r = api.patch(f"/dishes/{new_dish['id']}", json={field: value}, headers=staff_headers)
        assert r.status_code == 200
        got = api.get(f"/dishes/{new_dish['id']}").json()
        assert got[field] == value
        assert {k: v for k, v in got.items() if k not in (field, "available")} == \
               {k: v for k, v in new_dish.items() if k not in (field, "available")}

    @pytest.mark.parametrize("field, value", [
        ("price", 999), ("price", 1_500), ("stock", 501), ("stock", -1), ("name", "x"), ("category", "PIZZA"),
    ])
    def test_negative_patch_invalid_value_returns_422_and_data_unchanged(self, api, new_dish, staff_headers, field, value):
        r = api.patch(f"/dishes/{new_dish['id']}", json={field: value}, headers=staff_headers)
        check_error(r, 422, field=field)
        assert api.get(f"/dishes/{new_dish['id']}").json() == new_dish

    def test_negative_patch_unknown_dish_returns_404(self, api, staff_headers):
        r = api.patch("/dishes/9999", json={"price": 1_000}, headers=staff_headers)
        check_error(r, 404, "DISH_NOT_FOUND")

    def test_positive_delete_returns_204_then_get_returns_404(self, api, new_dish, staff_headers):
        r = api.delete(f"/dishes/{new_dish['id']}", headers=staff_headers)
        assert r.status_code == 204 and r.content == b""
        check_error(api.get(f"/dishes/{new_dish['id']}"), 404, "DISH_NOT_FOUND")  # State: món đã mất

    def test_negative_delete_unknown_dish_returns_404(self, api, staff_headers):
        r = api.delete("/dishes/9999", headers=staff_headers)
        check_error(r, 404, "DISH_NOT_FOUND")

    def test_negative_delete_dish_in_pending_order_returns_409(self, api, new_dish, staff_headers, sv1_headers, order):
        assert order(sv1_headers, [{"dish_id": new_dish["id"], "quantity": 1}]).status_code == 201
        r = api.delete(f"/dishes/{new_dish['id']}", headers=staff_headers)
        check_error(r, 409, "DISH_IN_USE")
        assert api.get(f"/dishes/{new_dish['id']}").status_code == 200            # món vẫn còn

    @pytest.mark.parametrize("final", ["CANCELLED", "PREPARING"])
    def test_edge_delete_allowed_when_order_no_longer_pending(self, api, new_dish, staff_headers, sv1_headers, order, final):
        placed = order(sv1_headers, [{"dish_id": new_dish["id"], "quantity": 1}]).json()
        if final == "CANCELLED":
            assert api.post(f"/orders/{placed['id']}/cancel", headers=sv1_headers).status_code == 200
        else:
            assert api.patch(f"/orders/{placed['id']}/status", json={"status": "PREPARING"}, headers=staff_headers).status_code == 200
        r = api.delete(f"/dishes/{new_dish['id']}", headers=staff_headers)
        assert r.status_code == 204
