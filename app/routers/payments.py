import hashlib
import json
import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db, SessionLocal
from app.dependencies import get_current_user, require_login
from app.models.marketplace import Product
from app.models.notification import Notification, NotificationType
from app.models.payment import (
    EscrowStatus,
    PaymentCallbackEvent,
    SellerAccount,
    Transaction,
    TransactionStatus,
    Wallet,
    WalletCredit,
)
from app.models.user import User
from app.services import mpesa as mpesa_svc
from app.services.notification import notify_payment_received, notify_listing_sold

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/payments", tags=["payments"])


class STKPushBody(BaseModel):
    product_id: int
    phone: str
    amount: str
    name: str
    email: str


def _amount(value: str) -> Decimal:
    try:
        amount = Decimal(value).quantize(Decimal("0.01"))
        if not amount.is_finite() or amount <= 0:
            raise InvalidOperation
        return amount
    except (InvalidOperation, ValueError) as exc:
        raise HTTPException(422, "Amount must be a valid currency value") from exc


def _txn_dict(t: Transaction) -> dict:
    return {
        "id": t.id,
        "transaction_id": t.transaction_id,
        "phone_number": t.phone_number,
        "amount": str(t.amount),
        "status": t.status.value,
        "mpesa_receipt_number": t.mpesa_receipt_number,
        "description": t.description,
        "name": t.name,
        "email": t.email,
        "transaction_date": t.transaction_date.strftime("%Y-%m-%d %H:%M:%S") if t.transaction_date else None,
        "date_created": t.date_created.isoformat() if t.date_created else None,
    }


@router.get("/form/{product_id}")
async def payment_form_data(
    product_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    # Return product + seller info needed to render the payment form in the SPA
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    seller = db.query(SellerAccount).filter(SellerAccount.user_id == product.user_id).first()
    return {
        "product": {
            "id": product.id,
            "name": product.product_name,
            "price": str(product.price),
            "image": f"/media/{product.product_image}" if product.product_image else None,
            "seller_username": product.user.username if product.user else "unknown",
        },
        "has_seller_account": seller is not None,
        "prefill": {
            "name": f"{current_user.first_name} {current_user.last_name}".strip() or current_user.username,
            "email": current_user.email,
        },
    }


@router.post("/stk")
async def stk_push(
    body: STKPushBody,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
    idempotency_key: Optional[str] = Header(None, alias="X-Idempotency-Key"),
):
    product = db.get(Product, body.product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    seller = db.query(SellerAccount).filter(SellerAccount.user_id == product.user_id).first()
    if not seller:
        raise HTTPException(404, "Seller account not found")
    requested_amount = _amount(body.amount)
    if requested_amount != product.price:
        raise HTTPException(409, "Payment amount does not match the product price")

    if idempotency_key:
        existing = db.query(Transaction).filter(
            Transaction.idempotency_key == idempotency_key
        ).first()
        if existing:
            if (
                existing.buyer_id == current_user.id
                and existing.product_id == product.id
                and existing.amount == requested_amount
            ):
                return {
                    "transaction_id": existing.id,
                    "message": "STK push already initiated",
                    "replayed": True,
                }
            raise HTTPException(409, "Idempotency key belongs to a different payment")

    existing = db.query(Transaction).filter(
        Transaction.buyer_id == current_user.id,
        Transaction.product_id == product.id,
        Transaction.amount == requested_amount,
        Transaction.status == TransactionStatus.pending,
        Transaction.phone_number == body.phone,
    ).order_by(Transaction.date_created.desc()).first()
    if existing:
        return {
            "transaction_id": existing.id,
            "message": "STK push already initiated",
            "replayed": True,
        }

    txn = Transaction(
        buyer_id=current_user.id,
        seller_id=seller.id,
        product_id=product.id,
        phone_number=body.phone,
        amount=product.price,
        idempotency_key=idempotency_key,
        status=TransactionStatus.pending,
        description="Awaiting callback",
        name=body.name,
        email=body.email,
    )
    db.add(txn)
    db.commit()
    db.refresh(txn)

    cfg = get_settings()
    callback_url = f"{cfg.APP_BASE_URL}/api/payments/callback?token={cfg.MPESA_CALLBACK_TOKEN}"

    try:
        data = await mpesa_svc.initiate_stk_push(
            phone=body.phone,
            amount=str(product.price),
            transaction_db_id=txn.id,
            callback_url=callback_url,
        )
        txn.transaction_id = data.get("CheckoutRequestID")
        txn.description = data.get("ResponseDescription", "STK push sent")
        db.commit()
    except Exception as exc:
        logger.error("STK push failed: %s", exc)
        txn.status = TransactionStatus.failed
        txn.description = "STK push initiation failed"
        db.commit()
        return JSONResponse({"error": "Payment request failed"}, status_code=500)

    return {"transaction_id": txn.id, "message": "STK push sent — check your phone"}


@router.post("/callback")
async def mpesa_callback(request: Request, token: Optional[str] = Query(None)):
    """M-Pesa webhook — validates shared secret before processing."""
    cfg = get_settings()
    if token != cfg.MPESA_CALLBACK_TOKEN:
        logger.warning("Invalid callback token")
        raise HTTPException(403, "Unauthorized callback token")

    try:
        data = await request.json()
    except Exception:
        return JSONResponse({"error": "Invalid JSON"}, status_code=400)

    stk = data.get("Body", {}).get("stkCallback", {})
    if not isinstance(result := stk.get("ResultCode"), int):
        return JSONResponse({"error": "Invalid callback result code"}, status_code=400)
    result_code = result
    result_desc = stk.get("ResultDesc", "")
    checkout_id = stk.get("CheckoutRequestID")
    if not isinstance(checkout_id, str) or not checkout_id:
        return JSONResponse({"error": "Invalid CheckoutRequestID"}, status_code=400)

    with SessionLocal() as db:
        txn = db.query(Transaction).filter(Transaction.transaction_id == checkout_id).with_for_update().first()
        if not txn:
            logger.warning("Unknown CheckoutRequestID: %s", checkout_id)
            return JSONResponse({"message": "Unknown transaction"})

        payload_text = json.dumps(data, sort_keys=True, separators=(",", ":"))
        event_key = hashlib.sha256(payload_text.encode()).hexdigest()
        existing_event = db.query(PaymentCallbackEvent).filter(
            PaymentCallbackEvent.event_key == event_key
        ).first()
        if existing_event:
            return JSONResponse({"message": "Callback already processed"})

        if result_code == 0:
            items = stk.get("CallbackMetadata", {}).get("Item", [])
            receipt = next((i.get("Value") for i in items if i.get("Name") == "MpesaReceiptNumber"), None)
            amount = next((i.get("Value") for i in items if i.get("Name") == "Amount"), None)
            date_str = next((i.get("Value") for i in items if i.get("Name") == "TransactionDate"), None)
            if receipt is None:
                return JSONResponse({"error": "Missing M-Pesa receipt"}, status_code=400)
            try:
                callback_amount = Decimal(str(amount)).quantize(Decimal("0.01"))
            except (InvalidOperation, ValueError):
                return JSONResponse({"error": "Invalid callback amount"}, status_code=400)
            if not callback_amount.is_finite() or callback_amount != txn.amount:
                return JSONResponse({"error": "Callback amount mismatch"}, status_code=409)
            duplicate_receipt = db.query(Transaction).filter(
                Transaction.id != txn.id,
                Transaction.mpesa_receipt_number == str(receipt),
            ).first()
            if duplicate_receipt:
                return JSONResponse({"error": "M-Pesa receipt already used"}, status_code=409)
            if txn.status != TransactionStatus.pending:
                event = PaymentCallbackEvent(
                    transaction_id=txn.id,
                    checkout_request_id=checkout_id,
                    event_key=event_key,
                    result_code=result_code,
                    result_description=result_desc,
                    mpesa_receipt_number=str(receipt),
                    payload=payload_text,
                )
                db.add(event)
                db.commit()
                return JSONResponse({"message": "Callback already processed"})
            txn.mpesa_receipt_number = receipt
            txn.transaction_date = datetime.strptime(str(date_str), "%Y%m%d%H%M%S") if date_str else None
            txn.status = TransactionStatus.success
            txn.description = "Payment successful"
            txn.escrow_status = EscrowStatus.held
            product = db.query(Product).filter(Product.id == txn.product_id).first()
            if product:
                db.add_all([
                    Notification(
                        user_id=product.user_id,
                        type=NotificationType.payment_received,
                        title="Payment received",
                        body=f"You received KES {txn.amount} for '{product.product_name}'.",
                        link="#/payments",
                    ),
                    Notification(
                        user_id=product.user_id,
                        type=NotificationType.listing_sold,
                        title="Listing sold!",
                        body=f"Your listing '{product.product_name}' has been purchased.",
                        link="#/analytics/seller",
                    ),
                    PaymentCallbackEvent(
                        transaction_id=txn.id,
                        checkout_request_id=checkout_id,
                        event_key=event_key,
                        result_code=result_code,
                        result_description=result_desc,
                        mpesa_receipt_number=str(receipt),
                        payload=payload_text,
                    ),
                ])
            else:
                db.add(PaymentCallbackEvent(
                    transaction_id=txn.id,
                    checkout_request_id=checkout_id,
                    event_key=event_key,
                    result_code=result_code,
                    result_description=result_desc,
                    mpesa_receipt_number=str(receipt),
                    payload=payload_text,
                ))
            db.commit()
        elif result_code == 1032:
            if txn.status != TransactionStatus.pending:
                db.add(PaymentCallbackEvent(
                    transaction_id=txn.id,
                    checkout_request_id=checkout_id,
                    event_key=event_key,
                    result_code=result_code,
                    result_description=result_desc,
                    payload=payload_text,
                ))
                db.commit()
                return JSONResponse({"message": "Callback already processed"})
            txn.status = TransactionStatus.cancelled
            txn.description = "Cancelled by user"
            db.add(PaymentCallbackEvent(
                transaction_id=txn.id,
                checkout_request_id=checkout_id,
                event_key=event_key,
                result_code=result_code,
                result_description=result_desc,
                payload=payload_text,
            ))
            db.commit()
        else:
            if txn.status != TransactionStatus.pending:
                db.add(PaymentCallbackEvent(
                    transaction_id=txn.id,
                    checkout_request_id=checkout_id,
                    event_key=event_key,
                    result_code=result_code,
                    result_description=result_desc,
                    payload=payload_text,
                ))
                db.commit()
                return JSONResponse({"message": "Callback already processed"})
            txn.status = TransactionStatus.failed
            txn.description = result_desc or "Payment failed"
            db.add(PaymentCallbackEvent(
                transaction_id=txn.id,
                checkout_request_id=checkout_id,
                event_key=event_key,
                result_code=result_code,
                result_description=result_desc,
                payload=payload_text,
            ))
            db.commit()

    return JSONResponse({"message": "Callback processed"})


@router.get("/{transaction_id}/status")
async def check_status(
    transaction_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    txn = db.get(Transaction, transaction_id)
    if not txn:
        raise HTTPException(404, "Transaction not found")
    seller = db.query(SellerAccount).filter(SellerAccount.id == txn.seller_id).with_for_update().first()
    if not current_user.is_admin and current_user.id not in {
        txn.buyer_id,
        seller.user_id if seller else None,
    }:
        raise HTTPException(403, "You are not allowed to view this transaction")
    status_map = {
        TransactionStatus.success: ("Success", "Payment successful"),
        TransactionStatus.failed: ("Failed", "Payment failed"),
        TransactionStatus.cancelled: ("Cancelled", "Cancelled by user"),
        TransactionStatus.pending: ("Pending", "Processing…"),
    }
    s, msg = status_map.get(txn.status, ("Pending", "Processing…"))
    return {"status": s, "message": msg}


@router.get("/")
async def list_payments(
    q: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    seller = db.query(SellerAccount).filter(SellerAccount.user_id == current_user.id).first()
    if not seller:
        return {"payments": [], "total_pages": 0, "current_page": 1}

    query = db.query(Transaction).filter(Transaction.seller_id == seller.id)
    if q:
        query = query.filter(or_(
            Transaction.phone_number.ilike(f"%{q}%"),
            Transaction.transaction_id.ilike(f"%{q}%"),
            Transaction.name.ilike(f"%{q}%"),
            Transaction.mpesa_receipt_number.ilike(f"%{q}%"),
        ))
    total = query.count()
    txns = query.order_by(Transaction.date_created.desc()).offset((page - 1) * 10).limit(10).all()
    return {
        "payments": [_txn_dict(t) for t in txns],
        "total_pages": max(1, (total + 9) // 10),
        "current_page": page,
    }


# Seller account sub-router
seller_router = APIRouter(prefix="/api/seller", tags=["seller"])


@seller_router.get("/me")
async def seller_account(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    account = db.query(SellerAccount).filter(SellerAccount.user_id == current_user.id).first()
    if not account:
        raise HTTPException(404, "Seller account not found")
    txns = (
        db.query(Transaction)
        .filter(Transaction.seller_id == account.id)
        .order_by(Transaction.date_created.desc())
        .limit(10)
        .all()
    )
    return {
        "balance": str(account.balance),
        "transactions": [_txn_dict(t) for t in txns],
    }


# seller_router is included in main.py


# ── Escrow Release ──────────────────────────────────────────────────────────

@router.post("/{transaction_id}/release")
async def release_escrow(
    transaction_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """
    Seller marks item as delivered — releases escrowed funds to seller balance.
    Call after buyer confirms receipt (buyer confirmation flow is Phase 2).
    """
    txn = db.query(Transaction).filter(Transaction.id == transaction_id).with_for_update().first()
    if not txn:
        raise HTTPException(404, "Transaction not found")
    if txn.escrow_status != EscrowStatus.held:
        raise HTTPException(400, f"Cannot release: escrow status is {txn.escrow_status.value}")
    # Verify the current user is the seller
    seller = db.query(SellerAccount).filter(
        SellerAccount.id == txn.seller_id
    ).with_for_update().first()
    if not seller or seller.user_id != current_user.id:
        raise HTTPException(403, "Only the seller can release escrow")
    txn.release_escrow(db)
    db.commit()
    logger.info("Escrow released for transaction %s by seller %s", transaction_id, current_user.id)
    return {"message": "Funds released to your balance", "new_balance": str(seller.balance)}


# ── Wallet (buyer refund credits) ───────────────────────────────────────────

wallet_router = APIRouter(prefix="/api/wallet", tags=["wallet"])


@wallet_router.get("/")
async def get_wallet(
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """Return buyer wallet balance and recent credit history. All amounts in KES."""
    wallet = db.query(Wallet).filter(Wallet.user_id == current_user.id).first()
    if not wallet:
        return {"balance": "0.00", "credits": []}
    credits = [
        {
            "amount": str(c.amount),
            "reason": c.reason,
            "transaction_ref": c.transaction_ref,
            "created_at": c.created_at.isoformat(),
        }
        for c in sorted(wallet.credits, key=lambda c: c.created_at, reverse=True)[:20]
    ]
    return {"balance": str(wallet.balance), "credits": credits}
