import json
from decimal import Decimal
from unittest.mock import AsyncMock, patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.payment import (
    EscrowStatus,
    PaymentCallbackEvent,
    SellerAccount,
    Transaction,
    TransactionStatus,
)
from app.models.payment import Wallet, WalletCredit
from app.models.marketplace import Product


def _seed_payment_fixtures(db: Session, user_id: int):
    account = SellerAccount(user_id=user_id, balance=Decimal("0.00"))
    db.add(account)
    db.flush()

    product = Product(
        product_name="Pay Product",
        price=Decimal("500.00"),
        product_description="A product to buy",
        user_id=user_id,
    )
    db.add(product)
    db.commit()
    db.refresh(account)
    db.refresh(product)
    return account, product


def _make_transaction(db: Session, seller_id: int, product_id: int, **kwargs) -> Transaction:
    txn = Transaction(
        buyer_id=kwargs.pop("buyer_id", seller_id),
        seller_id=seller_id,
        product_id=product_id,
        phone_number="254712345678",
        amount=Decimal("500.00"),
        status=TransactionStatus.pending,
        name="Test Buyer",
        email="buyer@example.com",
        **kwargs,
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)
    return txn


class TestPaymentFormData:
    def test_form_data_returns_product_info(self, client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        r = client.get(f"/api/payments/form/{product.id}")
        assert r.status_code == 200
        data = r.json()
        assert data["product"]["id"] == product.id
        assert data["has_seller_account"] is True
        assert "prefill" in data

    def test_form_data_product_not_found(self, client: TestClient):
        r = client.get("/api/payments/form/999999")
        assert r.status_code == 404

    def test_form_data_unauthenticated(self, anon_client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        r = anon_client.get(f"/api/payments/form/{product.id}")
        assert r.status_code == 401


class TestSTKPush:
    def test_stk_push_idempotency_replays_existing_transaction(self, client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        mock_response = {
            "CheckoutRequestID": "ws_CO_IDEMPOTENT",
            "ResponseDescription": "Success. Request accepted for processing",
        }
        with patch("app.services.mpesa.initiate_stk_push", new=AsyncMock(return_value=mock_response)):
            first = client.post("/api/payments/stk", headers={"X-Idempotency-Key": "payment-key-1"}, json={
                "product_id": product.id,
                "phone": "254712345678",
                "amount": "500",
                "name": "Test Buyer",
                "email": "buyer@example.com",
            })
            second = client.post("/api/payments/stk", headers={"X-Idempotency-Key": "payment-key-1"}, json={
                "product_id": product.id,
                "phone": "254712345678",
                "amount": "500",
                "name": "Test Buyer",
                "email": "buyer@example.com",
            })
        assert first.status_code == 200
        assert second.status_code == 200
        assert second.json()["transaction_id"] == first.json()["transaction_id"]
        assert db.query(Transaction).filter(Transaction.idempotency_key == "payment-key-1").count() == 1

    def test_stk_push_rejects_client_amount_mismatch(self, client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        response = client.post("/api/payments/stk", json={
            "product_id": product.id,
            "phone": "254712345678",
            "amount": "1",
            "name": "Buyer",
            "email": "buyer@example.com",
        })
        assert response.status_code == 409

    def test_stk_push_initiates(self, client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        mock_response = {
            "CheckoutRequestID": "ws_CO_123456",
            "ResponseDescription": "Success. Request accepted for processing",
        }
        with patch("app.services.mpesa.initiate_stk_push", new=AsyncMock(return_value=mock_response)):
            r = client.post("/api/payments/stk", json={
                "product_id": product.id,
                "phone": "254712345678",
                "amount": "500",
                "name": "Test Buyer",
                "email": "buyer@example.com",
            })
        assert r.status_code == 200
        data = r.json()
        assert "transaction_id" in data
        assert "STK push sent" in data["message"]

    def test_stk_push_product_not_found(self, client: TestClient):
        r = client.post("/api/payments/stk", json={
            "product_id": 999999,
            "phone": "254712345678",
            "amount": "500",
            "name": "Buyer",
            "email": "b@example.com",
        })
        assert r.status_code == 404

    def test_stk_push_no_seller_account(self, client: TestClient, db: Session, test_user):
        # Product exists but no seller account
        product = Product(
            product_name="Orphan Product",
            price=Decimal("100.00"),
            product_description="No seller",
            user_id=test_user.id,
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        r = client.post("/api/payments/stk", json={
            "product_id": product.id,
            "phone": "254712345678",
            "amount": "100",
            "name": "Buyer",
            "email": "b@example.com",
        })
        assert r.status_code == 404

    def test_stk_push_mpesa_api_failure(self, client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        with patch("app.services.mpesa.initiate_stk_push", new=AsyncMock(side_effect=Exception("API down"))):
            r = client.post("/api/payments/stk", json={
                "product_id": product.id,
                "phone": "254712345678",
                "amount": "500",
                "name": "Buyer",
                "email": "b@example.com",
            })
        assert r.status_code == 500


class TestCallback:
    def _callback_payload(self, checkout_id: str, result_code: int = 0):
        payload = {
            "Body": {
                "stkCallback": {
                    "CheckoutRequestID": checkout_id,
                    "ResultCode": result_code,
                    "ResultDesc": "The service request is processed successfully.",
                }
            }
        }
        if result_code == 0:
            payload["Body"]["stkCallback"]["CallbackMetadata"] = {
                "Item": [
                    {"Name": "Amount", "Value": 500},
                    {"Name": "MpesaReceiptNumber", "Value": "RCT123ABC"},
                    {"Name": "TransactionDate", "Value": 20240101120000},
                ]
            }
        return payload

    def test_callback_success_updates_transaction(self, anon_client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        txn = _make_transaction(db, account.id, product.id, transaction_id="ws_CO_SUCCESS")
        payload = self._callback_payload("ws_CO_SUCCESS", result_code=0)
        r = anon_client.post("/api/payments/callback?token=test-cb-token", json=payload)
        assert r.status_code == 200
        db.expire_all()
        updated = db.get(Transaction, txn.id)
        assert updated.status == TransactionStatus.success
        assert updated.escrow_status == EscrowStatus.held
        assert db.query(PaymentCallbackEvent).filter(
            PaymentCallbackEvent.transaction_id == txn.id
        ).count() == 1

    def test_duplicate_success_callback_is_idempotent(self, anon_client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        txn = _make_transaction(db, account.id, product.id, transaction_id="ws_CO_DUPLICATE")
        payload = self._callback_payload("ws_CO_DUPLICATE", result_code=0)
        first = anon_client.post("/api/payments/callback?token=test-cb-token", json=payload)
        second = anon_client.post("/api/payments/callback?token=test-cb-token", json=payload)
        assert first.status_code == 200
        assert second.status_code == 200
        assert db.query(PaymentCallbackEvent).filter(
            PaymentCallbackEvent.transaction_id == txn.id
        ).count() == 1

    def test_callback_rejects_amount_mismatch(self, anon_client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        txn = _make_transaction(db, account.id, product.id, transaction_id="ws_CO_AMOUNT")
        payload = self._callback_payload("ws_CO_AMOUNT", result_code=0)
        payload["Body"]["stkCallback"]["CallbackMetadata"]["Item"][0]["Value"] = 499
        r = anon_client.post("/api/payments/callback?token=test-cb-token", json=payload)
        assert r.status_code == 409
        db.expire_all()
        assert db.get(Transaction, txn.id).status == TransactionStatus.pending

    def test_callback_cancelled(self, anon_client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        txn = _make_transaction(db, account.id, product.id, transaction_id="ws_CO_CANCEL")
        payload = self._callback_payload("ws_CO_CANCEL", result_code=1032)
        r = anon_client.post("/api/payments/callback?token=test-cb-token", json=payload)
        assert r.status_code == 200

    def test_callback_invalid_token(self, anon_client: TestClient):
        r = anon_client.post("/api/payments/callback?token=wrongtoken", json={})
        assert r.status_code == 403

    def test_callback_unknown_checkout_id(self, anon_client: TestClient):
        payload = self._callback_payload("UNKNOWN_ID_99999", result_code=0)
        r = anon_client.post("/api/payments/callback?token=test-cb-token", json=payload)
        assert r.status_code == 200


class TestCheckStatus:
    def test_status_pending(self, client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        txn = _make_transaction(db, account.id, product.id)
        r = client.get(f"/api/payments/{txn.id}/status")
        assert r.status_code == 200
        assert r.json()["status"] == "Pending"

    def test_status_success(self, client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        txn = _make_transaction(db, account.id, product.id)
        txn.status = TransactionStatus.success
        db.commit()
        r = client.get(f"/api/payments/{txn.id}/status")
        assert r.json()["status"] == "Success"

    def test_status_not_found(self, client: TestClient):
        r = client.get("/api/payments/999999/status")
        assert r.status_code == 404

    def test_status_rejects_unrelated_user(self, client: TestClient, db: Session, test_user, test_user2):
        account, product = _seed_payment_fixtures(db, test_user.id)
        txn = _make_transaction(db, account.id, product.id, buyer_id=test_user.id)
        from app.dependencies import require_login
        from app.main import app

        app.dependency_overrides[require_login] = lambda: test_user2
        response = client.get(f"/api/payments/{txn.id}/status")
        assert response.status_code in {401, 403}


class TestListPayments:
    def test_list_payments_no_account_returns_empty(self, client: TestClient):
        r = client.get("/api/payments/")
        assert r.status_code == 200
        data = r.json()
        assert data["payments"] == []

    def test_list_payments_with_transactions(self, client: TestClient, db: Session, test_user):
        account, product = _seed_payment_fixtures(db, test_user.id)
        _make_transaction(db, account.id, product.id)
        r = client.get("/api/payments/")
        assert r.status_code == 200
        data = r.json()
        assert len(data["payments"]) >= 1
        assert "total_pages" in data


class TestSellerAccountAPI:
    def test_get_own_seller_account(self, client: TestClient, db: Session, test_user):
        _seed_payment_fixtures(db, test_user.id)
        r = client.get("/api/seller/me")
        assert r.status_code == 200
        data = r.json()
        assert "balance" in data
        assert "transactions" in data

    def test_get_seller_account_not_found(self, client: TestClient):
        r = client.get("/api/seller/me")
        assert r.status_code == 404


class TestEscrowRelease:
    def test_release_is_atomic_and_repeated_release_is_rejected(
        self,
        client: TestClient,
        db: Session,
        test_user,
    ):
        account, product = _seed_payment_fixtures(db, test_user.id)
        txn = _make_transaction(
            db,
            account.id,
            product.id,
            transaction_id="ws_CO_RELEASE",
        )
        txn.status = TransactionStatus.success
        txn.escrow_status = EscrowStatus.held
        db.commit()

        first = client.post(f"/api/payments/{txn.id}/release")
        second = client.post(f"/api/payments/{txn.id}/release")

        assert first.status_code == 200
        assert second.status_code == 400
        db.expire_all()
        assert db.get(SellerAccount, account.id).balance == Decimal("500.00")
        assert db.get(Transaction, txn.id).escrow_status == EscrowStatus.released


class TestRefund:
    def test_repeated_refund_does_not_credit_wallet_twice(
        self,
        client: TestClient,
        db: Session,
        test_user,
    ):
        test_user.is_admin = True
        db.commit()
        account, product = _seed_payment_fixtures(db, test_user.id)
        txn = _make_transaction(
            db,
            account.id,
            product.id,
            transaction_id="ws_CO_REFUND",
            buyer_id=test_user.id,
        )
        txn.status = TransactionStatus.success
        txn.escrow_status = EscrowStatus.held
        db.commit()

        first = client.post(
            f"/api/admin/transactions/{txn.id}/refund",
            data={"reason": "Customer requested refund"},
        )
        second = client.post(
            f"/api/admin/transactions/{txn.id}/refund",
            data={"reason": "Duplicate admin action"},
        )

        assert first.status_code == 200
        assert second.status_code == 200
        db.expire_all()
        wallet = db.query(Wallet).filter(Wallet.user_id == test_user.id).first()
        assert wallet is not None
        assert wallet.balance == Decimal("500.00")
        assert db.query(WalletCredit).filter(
            WalletCredit.transaction_ref == "ws_CO_REFUND"
        ).count() == 1
