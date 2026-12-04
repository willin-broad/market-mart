"""Reviews router.

Lifecycle:
  1. A Transaction reaches status=Success.
  2. Both buyer and seller may submit a review tied to that transaction_id.
  3. One review per (reviewer_id, product_id, role) — enforced by DB unique constraint.
  4. Fake-review prevention: reviewer must have a completed Transaction for the product.
"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_login
from app.models.marketplace import Product
from app.models.payment import SellerAccount, Transaction, TransactionStatus
from app.models.review import Review, ReviewRole
from app.models.user import User
from app.services.notification import notify_review_received
from app.services import uploads

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/reviews", tags=["reviews"])

PAGE_SIZE = 20


def _review_dict(r: Review) -> dict:
    images = [p.strip() for p in r.image_paths.split(",") if p.strip()] if r.image_paths else []
    return {
        "id": r.id,
        "reviewer_id": r.reviewer_id,
        "reviewer_username": r.reviewer.username if r.reviewer else "unknown",
        "reviewer_avatar": (
            f"/media/{r.reviewer.profile.profile_picture}"
            if r.reviewer and r.reviewer.profile and r.reviewer.profile.profile_picture != "default-profile.png"
            else None
        ),
        "reviewee_id": r.reviewee_id,
        "product_id": r.product_id,
        "transaction_id": r.transaction_id,
        "role": r.role.value,
        "stars": r.stars,
        "comment": r.comment,
        "images": images,
        "created_at": r.created_at.isoformat(),
    }


@router.post("/", status_code=201)
async def submit_review(
    reviewee_id: int = Form(...),
    product_id: int = Form(...),
    transaction_id: int = Form(...),
    role: str = Form(..., description="buyer or seller"),
    stars: int = Form(..., ge=1, le=5),
    comment: Optional[str] = Form(None),
    images: list[UploadFile] = File(default=[]),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    # Validate role
    try:
        review_role = ReviewRole(role)
    except ValueError:
        raise HTTPException(400, "Role must be 'buyer' or 'seller'")

    # Fake-review prevention: verify the transaction exists and is completed
    txn = db.get(Transaction, transaction_id)
    if not txn or txn.status != TransactionStatus.success:
        raise HTTPException(400, "Can only review after a completed transaction")

    # Verify current user was part of this transaction
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")

    if txn.product_id != product_id:
        raise HTTPException(400, "Transaction does not belong to this product")
    seller = db.query(SellerAccount).filter(SellerAccount.id == txn.seller_id).first()
    if seller is None:
        raise HTTPException(400, "Transaction seller is unavailable")
    if review_role == ReviewRole.buyer:
        if txn.buyer_id != current_user.id:
            raise HTTPException(403, "Only the buyer can submit a buyer-role review")
        expected_reviewee_id = seller.user_id
    else:
        if seller.user_id != current_user.id:
            raise HTTPException(403, "Only the seller can submit a seller-role review")
        expected_reviewee_id = txn.buyer_id
    if expected_reviewee_id is None or reviewee_id != expected_reviewee_id:
        raise HTTPException(400, "Reviewee does not match the transaction participant")

    # Check for duplicate
    existing = db.query(Review).filter(
        Review.reviewer_id == current_user.id,
        Review.product_id == product_id,
        Review.role == review_role,
    ).first()
    if existing:
        raise HTTPException(400, "You have already reviewed this transaction")

    # Upload review images (max 5)
    image_paths: list[str] = []
    for img in images[:5]:
        if img and img.filename:
            filename = await uploads.save_image(img, "reviews")
            image_paths.append(f"/media/{filename}")

    review = Review(
        reviewer_id=current_user.id,
        reviewee_id=reviewee_id,
        product_id=product_id,
        transaction_id=transaction_id,
        role=review_role,
        stars=stars,
        comment=comment,
        image_paths=",".join(image_paths) if image_paths else None,
    )
    db.add(review)
    db.commit()
    db.refresh(review)

    notify_review_received(db, expected_reviewee_id, current_user.username, stars)
    logger.info("Review %s created by user %s", review.id, current_user.id)
    return _review_dict(review)


@router.get("/")
async def list_user_reviews(
    user_id: int = Query(...),
    role: Optional[str] = Query(None, description="buyer or seller"),
    page: int = Query(1, ge=1),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """Reviews received by a user (as buyer or seller)."""
    query = db.query(Review).filter(Review.reviewee_id == user_id)
    if role:
        query = query.filter(Review.role == role)
    total = query.count()
    reviews = query.order_by(Review.created_at.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    avg = db.query(func.avg(Review.stars)).filter(Review.reviewee_id == user_id).scalar()
    return {
        "reviews": [_review_dict(r) for r in reviews],
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
        "avg_rating": round(float(avg), 1) if avg else None,
    }


@router.get("/product/{product_id}")
async def list_product_reviews(
    product_id: int,
    page: int = Query(1, ge=1),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    query = db.query(Review).filter(Review.product_id == product_id)
    total = query.count()
    reviews = query.order_by(Review.created_at.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    avg = db.query(func.avg(Review.stars)).filter(Review.product_id == product_id).scalar()
    return {
        "reviews": [_review_dict(r) for r in reviews],
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
        "avg_rating": round(float(avg), 1) if avg else None,
    }


@router.delete("/{review_id}")
async def delete_review(
    review_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    review = db.get(Review, review_id)
    if not review:
        raise HTTPException(404, "Review not found")
    if review.reviewer_id != current_user.id and not current_user.is_admin:
        raise HTTPException(403, "Not your review")
    db.delete(review)
    db.commit()
    return {"message": "Review deleted"}
