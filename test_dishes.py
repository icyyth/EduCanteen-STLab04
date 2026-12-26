"""API test REQ-01 đến REQ-03. Quy ước: lớp TestReqNN..., hàm test_positive_/negative_/edge_...
Dữ liệu gốc (theo đề): 10 món, id 1..10; RICE 2, NOODLE 3, DRINK 3, SNACK 2; món 8 (Nước cam) hết hàng."""
import math

import pytest
from jsonschema import validate

from conftest import check_error, is_json
from schemas import DISH, DISH_PAGE

SEED_TOTAL = 10


class TestReq01Pagination:
    def test_positive_default_page_has_5_items(self, api):
        r = api.get("/dishes")                                           # Act
        assert r.status_code == 200                                      # 1. status
        assert is_json(r)                                                # 2. header
        body = r.json()
        assert len(body["items"]) == 5                                   # 3. giá trị
        assert (body["page"], body["limit"], body["total"], body["total_pages"]) == (1, 5, SEED_TOTAL, 2)
        validate(body, DISH_PAGE)                                        # 4. schema
        assert r.elapsed.total_seconds() < 0.5                           # 5. thời gian

    def test_positive_page_2_returns_remaining_items(self, api):
        body = api.get("/dishes", params={"page": 2}).json()
        assert body["page"] == 2 and len(body["items"]) == 5
        first_page_ids = {d["id"] for d in api.get("/dishes").json()["items"]}
        assert first_page_ids.isdisjoint(d["id"] for d in body["items"])

    @pytest.mark.parametrize("limit", [1, 20])
    def test_edge_limit_boundaries_are_accepted(self, api, limit):
        r = api.get("/dishes", params={"limit": limit})
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH_PAGE)
        assert body["limit"] == limit
        assert len(body["items"]) == min(limit, SEED_TOTAL)
        assert body["total_pages"] == math.ceil(SEED_TOTAL / limit)

    @pytest.mark.parametrize("limit, pages", [(3, 4), (4, 3), (7, 2), (10, 1)])
    def test_edge_total_pages_is_ceil_of_total_over_limit(self, api, limit, pages):
        body = api.get("/dishes", params={"limit": limit}).json()
        assert body["total"] == SEED_TOTAL and body["total_pages"] == pages

    @pytest.mark.parametrize("page", ["0", "-1", "abc", ""])
    def test_negative_invalid_page_returns_422(self, api, page):
        r = api.get("/dishes", params={"page": page})
        check_error(r, 422, "INVALID_PARAM", "page")

    @pytest.mark.parametrize("limit", ["0", "21", "-5", "abc", "", "1.5"])
    def test_negative_invalid_limit_returns_422(self, api, limit):
        r = api.get("/dishes", params={"limit": limit})
        check_error(r, 422, "INVALID_PARAM", "limit")


class TestReq02Filter:
    @pytest.mark.parametrize("category, expected_total", [("RICE", 2), ("NOODLE", 3), ("DRINK", 3), ("SNACK", 2)])
    def test_positive_filter_by_category(self, api, category, expected_total):
        r = api.get("/dishes", params={"category": category, "limit": 20})
        assert r.status_code == 200
        body = r.json()
        validate(body, DISH_PAGE)
        assert body["total"] == expected_total
        assert {d["category"] for d in body["items"]} == {category}

    @pytest.mark.parametrize("raw", ["rice", "Rice", "nOoDlE", "drink"])
    def test_edge_category_is_case_insensitive(self, api, raw):
        r = api.get("/dishes", params={"category": raw, "limit": 20})
        assert r.status_code == 200
        items = r.json()["items"]
        assert items and {d["category"] for d in items} == {raw.upper()}

    def test_positive_available_true_returns_only_in_stock(self, api):
        body = api.get("/dishes", params={"available": "true", "limit": 20}).json()
        assert body["total"] == SEED_TOTAL - 1                       # món 8 hết hàng
        assert all(d["stock"] > 0 for d in body["items"])
        assert 8 not in {d["id"] for d in body["items"]}

    def test_edge_available_true_combined_with_category(self, api):
        body = api.get("/dishes", params={"category": "DRINK", "available": "true", "limit": 20}).json()
        assert sorted(d["id"] for d in body["items"]) == [6, 7]      # Nước cam (id 8, stock 0) bị loại

    @pytest.mark.parametrize("category", ["PIZZA", "123", "r1ce"])
    def test_negative_unknown_category_returns_422(self, api, category):
        r = api.get("/dishes", params={"category": category})
        check_error(r, 422, "INVALID_PARAM", "category")


class TestReq03DishDetail:
    def test_positive_get_dish_matches_seed_data(self, api):
        r = api.get("/dishes/1")
        assert r.status_code == 200 and is_json(r)
        body = r.json()
        validate(body, DISH)
        assert body == {"id": 1, "name": "Cơm gà xối mỡ", "category": "RICE", "price": 35000,
                        "stock": 20, "available": True}

    @pytest.mark.parametrize("dish_id", [1, 10])
    def test_positive_available_true_when_stock_positive(self, api, dish_id):
        body = api.get(f"/dishes/{dish_id}").json()
        assert body["stock"] > 0 and body["available"] is True

    def test_edge_seed_dish_without_stock_is_unavailable(self, api):
        body = api.get("/dishes/8").json()                           # Nước cam, stock 0
        validate(body, DISH)
        assert body["stock"] == 0
        assert body["available"] is False

    @pytest.mark.parametrize("stock, available", [(0, False), (1, True)])
    def test_edge_available_flips_at_stock_boundary(self, api, create_dish, stock, available):
        dish_id = create_dish(stock=stock).json()["id"]              # Arrange: món có tồn kho biết trước
        body = api.get(f"/dishes/{dish_id}").json()                  # Act
        assert body["stock"] == stock                                # Assert
        assert body["available"] is available

    @pytest.mark.parametrize("dish_id", ["9999", "0"])
    def test_negative_dish_not_found_returns_404(self, api, dish_id):
        r = api.get(f"/dishes/{dish_id}")
        check_error(r, 404, "DISH_NOT_FOUND")

    @pytest.mark.parametrize("dish_id", ["abc", "1.5", "-1"])
    def test_negative_non_numeric_id_returns_422(self, api, dish_id):
        r = api.get(f"/dishes/{dish_id}")
        check_error(r, 422, "INVALID_PARAM", "id")
