import io
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def _make_product(db: Session, user_id: int, name: str = "Test Product") -> "Product":
    from app.models.marketplace import Product
    from app.models.payment import SellerAccount
    product = Product(
        product_name=name,
        price=Decimal("999.00"),
        product_description="A test product",
        user_id=user_id,
    )
    db.add(product)
    if not db.query(SellerAccount).filter(SellerAccount.user_id == user_id).first():
        db.add(SellerAccount(user_id=user_id))
    db.commit()
    db.refresh(product)
    return product


class TestListProducts:
    def test_list_requires_auth(self, anon_client: TestClient):
        r = anon_client.get("/api/products/")
        assert r.status_code == 401

    def test_list_returns_products(self, client: TestClient, db: Session, test_user):
        _make_product(db, test_user.id, "Visible Product XYZ")
        r = client.get("/api/products/")
        assert r.status_code == 200
        names = [p["product_name"] for p in r.json()["products"]]
        assert "Visible Product XYZ" in names


class TestCreateProduct:
    def test_create_product(self, client: TestClient, db: Session, test_user):
        from app.models.payment import SellerAccount
        r = client.post("/api/products/", data={
            "product_name": "My Widget",
            "price": "750",
            "product_description": "A great widget",
        })
        assert r.status_code == 201
        assert r.json()["product_name"] == "My Widget"
        # SellerAccount should be auto-created
        account = db.query(SellerAccount).filter(SellerAccount.user_id == test_user.id).first()
        assert account is not None

    def test_create_product_invalid_price(self, client: TestClient):
        r = client.post("/api/products/", data={
            "product_name": "Bad Product",
            "price": "not-a-number",
            "product_description": "desc",
        })
        assert r.status_code == 400

    def test_create_product_zero_price(self, client: TestClient):
        r = client.post("/api/products/", data={
            "product_name": "Free Product",
            "price": "0",
            "product_description": "desc",
        })
        assert r.status_code == 400


class TestGetProduct:
    def test_get_product(self, client: TestClient, db: Session, test_user):
        product = _make_product(db, test_user.id)
        r = client.get(f"/api/products/{product.id}")
        assert r.status_code == 200
        assert r.json()["id"] == product.id

    def test_get_nonexistent_product(self, client: TestClient):
        r = client.get("/api/products/999999")
        assert r.status_code == 404


class TestUpdateProduct:
    def test_update_own_product(self, client: TestClient, db: Session, test_user):
        product = _make_product(db, test_user.id)
        r = client.patch(f"/api/products/{product.id}", data={
            "product_name": "Updated Name",
            "product_description": "Updated desc",
        })
        assert r.status_code == 200
        assert r.json()["product_name"] == "Updated Name"
        db.refresh(product)
        assert product.product_name == "Updated Name"

    def test_update_other_product_forbidden(self, client: TestClient, db: Session, test_user2):
        product = _make_product(db, test_user2.id)
        r = client.patch(f"/api/products/{product.id}", data={
            "product_name": "Hacked",
            "product_description": "Hacked",
        })
        assert r.status_code == 403


class TestDeleteProduct:
    def test_delete_own_product(self, client: TestClient, db: Session, test_user):
        product = _make_product(db, test_user.id)
        r = client.delete(f"/api/products/{product.id}")
        assert r.status_code == 200
        assert r.json()["message"] == "Product deleted"

    def test_delete_other_product_forbidden(self, client: TestClient, db: Session, test_user2):
        product = _make_product(db, test_user2.id)
        r = client.delete(f"/api/products/{product.id}")
        assert r.status_code == 403


class TestMyProducts:
    def test_my_products_shows_only_own(self, client: TestClient, db: Session, test_user, test_user2):
        _make_product(db, test_user.id, "OwnedByTestUser")
        _make_product(db, test_user2.id, "OwnedByOther")
        r = client.get("/api/products/mine")
        assert r.status_code == 200
        names = [p["product_name"] for p in r.json()["products"]]
        assert "OwnedByTestUser" in names
        assert "OwnedByOther" not in names

    def test_my_products_empty(self, client: TestClient):
        r = client.get("/api/products/mine")
        assert r.status_code == 200
        assert r.json()["products"] == []
