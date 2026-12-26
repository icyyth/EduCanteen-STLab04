"""Ví dụ SAI: test tạo món trên server nhưng không dọn -> chạy lần 2 bị 409."""
from conftest import ApiClient, bearer


def test_create_dish_che_dau():
    api = ApiClient()
    r = api.post("/dishes", json={"name": "Chè đậu", "category": "SNACK", "price": 12000, "stock": 5},
                 headers=bearer(api, "STAFF"))
    assert r.status_code == 201
