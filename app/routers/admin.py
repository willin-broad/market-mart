"""Admin router — platform management (is_admin=True required on all endpoints).

All destructive actions are written to AuditLog with a required reason field.
"""
import json
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_login
from app.models.marketplace import Product
from app.models.payment import (
    EscrowStatus,
    SellerAccount,
    Transaction,
    TransactionStatus,
    Wallet,
    WalletCredit,
)
from app.models.post import Post
from app.models.safety import AuditLog, BannedWord
from app.models.user import User
from app.services.notification import create_notification
from app.models.notification import NotificationType

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin", tags=["admin"])

PAGE_SIZE = 25


def _require_admin(current_user: User = Depends(require_login)) -> User:
    if not current_user.is_admin:
        raise HTTPException(403, "Admin access required")
    return current_user


def _audit(db: Session, admin_id: int, action: str, target_type: str, target_id: int,
           reason: Optional[str] = None, meta: Optional[dict] = None):
    db.add(AuditLog(
        admin_id=admin_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        reason=reason,
        meta=json.dumps(meta) if meta else None,
    ))
    db.commit()


# ── Stats ──────────────────────────────────────────────────────────────────

@router.get("/stats")
async def platform_stats(admin: User = Depends(_require_admin), db: Session = Depends(get_db)):
    """Dashboard summary numbers."""
    return {
        "users": db.query(func.count(User.id)).scalar(),
        "active_users": db.query(func.count(User.id)).filter(User.is_active == True).scalar(),  # noqa: E712
        "listings": db.query(func.count(Product.id)).scalar(),
        "posts": db.query(func.count(Post.id)).scalar(),
        "transactions": db.query(func.count(Transaction.id)).scalar(),
        "successful_transactions": db.query(func.count(Transaction.id)).filter(
            Transaction.status == TransactionStatus.success
        ).scalar(),
        "revenue": str(
            db.query(func.sum(Transaction.amount)).filter(
                Transaction.status == TransactionStatus.success
            ).scalar() or 0
        ),
        "pending_reports": 0,  # Populated separately via /api/reports/
    }


# ── Users ──────────────────────────────────────────────────────────────────

@router.get("/users")
async def list_users(
    q: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(User)
    if q:
        query = query.filter(User.username.ilike(f"%{q}%") | User.email.ilike(f"%{q}%"))
    total = query.count()
    users = query.order_by(User.created_at.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    return {
        "users": [
            {
                "id": u.id, "username": u.username, "email": u.email,
                "is_active": u.is_active, "is_admin": u.is_admin,
                "created_at": u.created_at.isoformat(),
            }
            for u in users
        ],
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
    }


@router.patch("/users/{user_id}/suspend")
async def suspend_user(
    user_id: int,
    reason: str = Form(...),
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    if user.is_admin:
        raise HTTPException(403, "Cannot suspend another admin")
    user.is_active = not user.is_active
    action = "unsuspend_user" if user.is_active else "suspend_user"
    db.commit()
    _audit(db, admin.id, action, "user", user_id, reason=reason)
    msg = "Account reinstated" if user.is_active else "Account suspended"
    create_notification(db, user_id, NotificationType.system, msg,
                        f"Admin action: {reason}", link=None)
    return {"is_active": user.is_active, "message": msg}


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: int,
    reason: str = Form(...),
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    if user.is_admin:
        raise HTTPException(403, "Cannot delete another admin")
    _audit(db, admin.id, "delete_user", "user", user_id, reason=reason,
           meta={"username": user.username, "email": user.email})
    db.delete(user)
    db.commit()
    return {"message": "User account deleted"}


# ── Listings ───────────────────────────────────────────────────────────────

@router.get("/listings")
async def list_all_listings(
    q: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    query = db.query(Product)
    if q:
        query = query.filter(Product.product_name.ilike(f"%{q}%"))
    total = query.count()
    products = query.order_by(Product.created_at.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    return {
        "listings": [
            {
                "id": p.id, "product_name": p.product_name, "price": str(p.price),
                "status": p.status.value, "seller_username": p.user.username if p.user else "?",
                "is_featured": p.is_featured, "created_at": p.created_at.isoformat(),
            }
            for p in products
        ],
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
    }


@router.delete("/listings/{product_id}")
async def admin_delete_listing(
    product_id: int,
    reason: str = Form(...),
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    seller_id = product.user_id
    _audit(db, admin.id, "delete_listing", "product", product_id, reason=reason,
           meta={"product_name": product.product_name})
    db.delete(product)
    db.commit()
    create_notification(db, seller_id, NotificationType.system, "Listing removed",
                        f"Your listing was removed. Reason: {reason}")
    return {"message": "Listing deleted"}


@router.patch("/listings/{product_id}/feature")
async def toggle_feature(
    product_id: int,
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    product.is_featured = not product.is_featured
    db.commit()
    _audit(db, admin.id, "feature_listing" if product.is_featured else "unfeature_listing",
           "product", product_id)
    return {"is_featured": product.is_featured}


# ── Transactions ───────────────────────────────────────────────────────────

@router.get("/transactions")
async def list_all_transactions(
    page: int = Query(1, ge=1),
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    total = db.query(Transaction).count()
    txns = db.query(Transaction).order_by(Transaction.date_created.desc()).offset(
        (page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    return {
        "transactions": [
            {
                "id": t.id, "amount": str(t.amount), "status": t.status.value,
                "escrow_status": t.escrow_status.value,
                "phone_number": t.phone_number, "name": t.name,
                "mpesa_receipt_number": t.mpesa_receipt_number,
                "date_created": t.date_created.isoformat(),
            }
            for t in txns
        ],
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
    }


@router.post("/transactions/{txn_id}/refund")
async def admin_refund(
    txn_id: int,
    reason: str = Form(..., description="Required reason logged to AuditLog"),
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    """
    Admin-initiated refund:
    - Marks transaction as Refunded in escrow.
    - Credits buyer wallet with the transaction amount.
    - Deducts from seller balance if already released.
    - Logs to AuditLog with the required reason field.
    """
    txn = db.query(Transaction).filter(Transaction.id == txn_id).with_for_update().first()
    if not txn:
        raise HTTPException(404, "Transaction not found")
    if txn.escrow_status == EscrowStatus.refunded:
        return {"message": f"Transaction {txn_id} was already refunded."}
    if txn.status != TransactionStatus.success:
        raise HTTPException(400, "Can only refund successful transactions")

    if txn.buyer_id is None:
        raise HTTPException(409, "Cannot refund a legacy transaction without a buyer")
    wallet = db.query(Wallet).filter(Wallet.user_id == txn.buyer_id).with_for_update().first()
    if wallet is None:
        wallet = Wallet(user_id=txn.buyer_id, balance=0)
        db.add(wallet)
        db.flush()
    wallet.balance += txn.amount

    if txn.escrow_status == EscrowStatus.released:
        seller = db.query(SellerAccount).filter(
            SellerAccount.id == txn.seller_id
        ).with_for_update().first()
        if seller is None:
            raise HTTPException(409, "Seller account not found")
        if seller.balance < txn.amount:
            raise HTTPException(409, "Seller balance is insufficient to process the refund")
        seller.balance -= txn.amount

    txn.escrow_status = EscrowStatus.refunded
    db.add(WalletCredit(
        wallet_id=wallet.id,
        amount=txn.amount,
        reason=f"Refund for transaction {txn.id}",
        transaction_ref=txn.transaction_id,
    ))
    db.add(AuditLog(
        admin_id=admin.id,
        action="refund",
        target_type="transaction",
        target_id=txn_id,
        reason=reason,
        meta=json.dumps({
            "amount": str(txn.amount),
            "receipt": txn.mpesa_receipt_number,
        }),
    ))
    db.commit()
    logger.info("Admin %s refunded transaction %s. Reason: %s", admin.id, txn_id, reason)
    return {"message": f"Transaction {txn_id} marked as refunded. Reason logged."}


# ── Banned Words ───────────────────────────────────────────────────────────

@router.get("/banned-words")
async def list_banned_words(admin: User = Depends(_require_admin), db: Session = Depends(get_db)):
    words = db.query(BannedWord).order_by(BannedWord.word).all()
    return [{"id": w.id, "word": w.word} for w in words]


@router.post("/banned-words", status_code=201)
async def add_banned_word(
    word: str = Form(...),
    admin: User = Depends(_require_admin),
    db: Session = Depends(get_db),
):
    word = word.strip().lower()
    if db.query(BannedWord).filter(BannedWord.word == word).first():
        return {"message": "Word already banned"}
    db.add(BannedWord(word=word))
    db.commit()
    return {"message": f"'{word}' added to banned list"}
