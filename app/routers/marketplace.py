import logging
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_login
from app.models.favorite import Favorite
from app.models.marketplace import LISTING_CATEGORIES, ListingCondition, ListingStatus, Product, ProductImage
from app.models.payment import SellerAccount
from app.models.review import Review
from app.models.user import User
from app.services import uploads

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/products", tags=["marketplace"])

PAGE_SIZE = 20


def _product_dict(p: Product, current_user_id: Optional[int] = None, db: Optional[Session] = None) -> dict:
    # Compute average rating from reviews
    avg_rating = None
    review_count = 0
    if db:
        rows = db.query(func.avg(Review.stars), func.count(Review.id)).filter(Review.product_id == p.id).one()
        avg_rating = round(float(rows[0]), 1) if rows[0] else None
        review_count = rows[1] or 0

    is_favorited = False
    if current_user_id and db:
        is_favorited = db.query(Favorite).filter(
            Favorite.user_id == current_user_id, Favorite.product_id == p.id
        ).first() is not None

    extra_images = [{"path": f"/media/{img.image_path}", "sort_order": img.sort_order} for img in (p.images or [])]

    return {
        "id": p.id,
        "product_name": p.product_name,
        "price": str(p.price),
        "product_description": p.product_description,
        "product_image": f"/media/{p.product_image}" if p.product_image else None,
        "images": extra_images,
        "video_url": p.video_url,
        "user_id": p.user_id,
        "seller_username": p.user.username if p.user else "unknown",
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "category": p.category,
        "condition": p.condition.value if p.condition else None,
        "location": p.location,
        "tags": p.tags.split(",") if p.tags else [],
        "brand": p.brand,
        "quantity": p.quantity,
        "status": p.status.value if p.status else "Active",
        "is_negotiable": p.is_negotiable,
        "delivery_available": p.delivery_available,
        "view_count": p.view_count,
        "favorite_count": p.favorite_count,
        "is_featured": p.is_featured,
        "avg_rating": avg_rating,
        "review_count": review_count,
        "is_favorited": is_favorited,
    }


@router.get("/categories")
async def list_categories(db: Session = Depends(get_db)):#Return available categories with listing counts
    counts = dict(
        db.query(Product.category, func.count(Product.id))
        .filter(Product.status == ListingStatus.active, Product.category.isnot(None))
        .group_by(Product.category)
        .all()
    )
    return [{"name": c, "count": counts.get(c, 0)} for c in LISTING_CATEGORIES]


@router.get("/")
async def list_products(
    q: Optional[str] = Query(None, description="Full-text search on name, description, brand, tags"),
    category: Optional[str] = Query(None),
    condition: Optional[str] = Query(None),
    min_price: Optional[float] = Query(None, ge=0),
    max_price: Optional[float] = Query(None, ge=0),
    location: Optional[str] = Query(None),
    sort: str = Query("newest", enum=["newest", "price_asc", "price_desc", "popular", "featured"]),
    page: int = Query(1, ge=1),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    #Paginated product listing with search and filters.
    
    query = db.query(Product).filter(Product.status == ListingStatus.active)

    if q:
        like = f"%{q}%"
        query = query.filter(or_(
            Product.product_name.ilike(like),
            Product.product_description.ilike(like),
            Product.brand.ilike(like),
            Product.tags.ilike(like),
        ))
    if category:
        query = query.filter(Product.category == category)
    if condition:
        query = query.filter(Product.condition == condition)
    if min_price is not None:
        query = query.filter(Product.price >= Decimal(str(min_price)))
    if max_price is not None:
        query = query.filter(Product.price <= Decimal(str(max_price)))
    if location:
        query = query.filter(Product.location.ilike(f"%{location}%"))

    sort_map = {
        "newest": Product.created_at.desc(),
        "price_asc": Product.price.asc(),
        "price_desc": Product.price.desc(),
        "popular": Product.view_count.desc(),
        "featured": Product.is_featured.desc(),
    }
    query = query.order_by(sort_map.get(sort, Product.created_at.desc()))

    total = query.count()
    products = query.offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()

    return {
        "products": [_product_dict(p, current_user.id, db) for p in products],
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
        "page_size": PAGE_SIZE,
    }


@router.get("/mine")
async def my_products(
    page: int = Query(1, ge=1),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    query = db.query(Product).filter(Product.user_id == current_user.id)
    total = query.count()
    products = query.order_by(Product.created_at.desc()).offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    return {
        "products": [_product_dict(p, current_user.id, db) for p in products],
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
    }


@router.post("/", status_code=201)
async def create_product(
    product_name: str = Form(...),
    price: str = Form(...),
    product_description: str = Form(...),
    category: Optional[str] = Form(None),
    condition: str = Form("New"),
    location: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    brand: Optional[str] = Form(None),
    quantity: int = Form(1),
    is_negotiable: bool = Form(False),
    delivery_available: bool = Form(False),
    video_url: Optional[str] = Form(None),
    status: str = Form("Active"),
    product_image: Optional[UploadFile] = File(None),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    try:
        price_dec = Decimal(price)
    except Exception:
        raise HTTPException(400, "Invalid price")
    if price_dec <= 0:
        raise HTTPException(400, "Price must be greater than zero")

    image_path: Optional[str] = None
    if product_image and product_image.filename:
        image_path = await uploads.save_image(product_image, "products")

    product = Product(
        product_name=product_name,
        price=price_dec,
        product_description=product_description,
        product_image=image_path,
        user_id=current_user.id,
        category=category,
        condition=condition,
        location=location,
        tags=tags,
        brand=brand,
        quantity=quantity,
        is_negotiable=is_negotiable,
        delivery_available=delivery_available,
        video_url=video_url,
        status=status,
    )
    db.add(product)
    if not db.query(SellerAccount).filter(SellerAccount.user_id == current_user.id).first():
        db.add(SellerAccount(user_id=current_user.id))
    db.commit()
    db.refresh(product)
    return _product_dict(product, current_user.id, db)


@router.get("/{product_id}")
async def get_product(
    product_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    # Increment view counter
    product.view_count = (product.view_count or 0) + 1
    db.commit()
    return _product_dict(product, current_user.id, db)


@router.patch("/{product_id}")
async def update_product(
    product_id: int,
    product_name: str = Form(...),
    product_description: str = Form(...),
    category: Optional[str] = Form(None),
    condition: Optional[str] = Form(None),
    location: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    brand: Optional[str] = Form(None),
    quantity: Optional[int] = Form(None),
    is_negotiable: Optional[bool] = Form(None),
    delivery_available: Optional[bool] = Form(None),
    video_url: Optional[str] = Form(None),
    status: Optional[str] = Form(None),
    product_image: Optional[UploadFile] = File(None),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    if product.user_id != current_user.id:
        raise HTTPException(403, "Not your product")

    product.product_name = product_name
    product.product_description = product_description
    if category is not None: product.category = category
    if condition is not None: product.condition = condition
    if location is not None: product.location = location
    if tags is not None: product.tags = tags
    if brand is not None: product.brand = brand
    if quantity is not None: product.quantity = quantity
    if is_negotiable is not None: product.is_negotiable = is_negotiable
    if delivery_available is not None: product.delivery_available = delivery_available
    if video_url is not None: product.video_url = video_url
    if status is not None: product.status = status

    if product_image and product_image.filename:
        product.product_image = await uploads.save_image(product_image, "products")

    db.commit()
    db.refresh(product)
    return _product_dict(product, current_user.id, db)


@router.delete("/{product_id}")
async def delete_product(
    product_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")
    if product.user_id != current_user.id:
        raise HTTPException(403, "Not your product")
    db.delete(product)
    db.commit()
    return {"message": "Product deleted"}
