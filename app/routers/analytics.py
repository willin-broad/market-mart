"""Analytics router — seller, buyer, and platform dashboards."""
import logging
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_login
from app.models.favorite import Favorite
from app.models.marketplace import Product
from app.models.payment import SellerAccount, Transaction, TransactionStatus
from app.models.review import Review
from app.models.user import User

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/seller")
async def seller_dashboard(
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """
    Seller sees: revenue, views, favorites, messages count, orders, reviews, inventory.
    All amounts in KES.
    """
    account = db.query(SellerAccount).filter(SellerAccount.user_id == current_user.id).first()

    total_revenue = "0.00"
    order_count = 0
    if account:
        result = db.query(func.sum(Transaction.amount), func.count(Transaction.id)).filter(
            Transaction.seller_id == account.id,
            Transaction.status == TransactionStatus.success,
        ).one()
        total_revenue = str(result[0] or 0)
        order_count = result[1] or 0

    # Listings stats
    listings = db.query(Product).filter(Product.user_id == current_user.id).all()
    total_views = sum(p.view_count or 0 for p in listings)
    total_favorites = sum(p.favorite_count or 0 for p in listings)
    active_count = sum(1 for p in listings if p.status and p.status.value == "Active")
    sold_count = sum(1 for p in listings if p.status and p.status.value == "Sold")
    draft_count = sum(1 for p in listings if p.status and p.status.value == "Draft")

    # Reviews received as seller
    review_stats = db.query(func.avg(Review.stars), func.count(Review.id)).filter(
        Review.reviewee_id == current_user.id, Review.role == "seller"
    ).one()
    avg_rating = round(float(review_stats[0]), 1) if review_stats[0] else None
    review_count = review_stats[1] or 0

    # Balance
    balance = str(account.balance) if account else "0.00"

    return {
        "balance": balance,
        "total_revenue": total_revenue,
        "order_count": order_count,
        "total_views": total_views,
        "total_favorites": total_favorites,
        "inventory": {
            "active": active_count,
            "sold": sold_count,
            "draft": draft_count,
            "total": len(listings),
        },
        "avg_rating": avg_rating,
        "review_count": review_count,
    }


@router.get("/buyer")
async def buyer_dashboard(
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """Buyer sees: orders, saved items, reviews given."""
    # Orders: transactions linked via phone — limited without buyer_id on Transaction
    # TODO: add buyer_user_id to Transaction model for accurate buyer-side order lookup
    saved_count = db.query(func.count(Favorite.id)).filter(
        Favorite.user_id == current_user.id
    ).scalar() or 0

    reviews_given = db.query(func.count(Review.id)).filter(
        Review.reviewer_id == current_user.id
    ).scalar() or 0

    return {
        "saved_items": saved_count,
        "reviews_given": reviews_given,
        # Placeholder — populate once buyer_user_id is on Transaction
        "orders": 0,
    }


@router.get("/platform")
async def platform_analytics(
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """Admin: platform-wide analytics — daily users, revenue, top categories."""
    if not current_user.is_admin:
        from fastapi import HTTPException
        raise HTTPException(403, "Admin access required")

    # Daily active signups (last 7 days)
    seven_days_ago = datetime.utcnow() - timedelta(days=7)
    daily_signups = db.query(
        func.date(User.created_at).label("day"),
        func.count(User.id).label("count"),
    ).filter(User.created_at >= seven_days_ago).group_by(func.date(User.created_at)).all()

    # Revenue per day (last 7 days)
    daily_revenue = db.query(
        func.date(Transaction.date_created).label("day"),
        func.sum(Transaction.amount).label("revenue"),
    ).filter(
        Transaction.status == TransactionStatus.success,
        Transaction.date_created >= seven_days_ago,
    ).group_by(func.date(Transaction.date_created)).all()

    # Top categories by listing count
    top_categories = db.query(
        Product.category, func.count(Product.id).label("count")
    ).filter(Product.category.isnot(None)).group_by(Product.category).order_by(
        func.count(Product.id).desc()
    ).limit(10).all()

    return {
        "daily_signups": [{"day": str(r.day), "count": r.count} for r in daily_signups],
        "daily_revenue": [{"day": str(r.day), "revenue": str(r.revenue or 0)} for r in daily_revenue],
        "top_categories": [{"category": r.category, "count": r.count} for r in top_categories],
    }
