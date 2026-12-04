import logging
from typing import Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_login
from app.models.favorite import Collection, CollectionItem, Favorite
from app.models.marketplace import Product
from app.models.user import User
from app.routers.marketplace import _product_dict

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/favorites", tags=["favorites"])

PAGE_SIZE = 20


@router.get("/")
async def list_favorites(
    page: int = Query(1, ge=1),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """All products saved by the current user, paginated."""
    query = (
        db.query(Favorite)
        .filter(Favorite.user_id == current_user.id)
        .order_by(Favorite.created_at.desc())
    )
    total = query.count()
    favs = query.offset((page - 1) * PAGE_SIZE).limit(PAGE_SIZE).all()
    products = []
    for f in favs:
        p = db.get(Product, f.product_id)
        if p:
            products.append(_product_dict(p, current_user.id, db))
    return {
        "products": products,
        "total": total,
        "page": page,
        "total_pages": max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE),
    }


@router.post("/{product_id}")
async def toggle_favorite(
    product_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    """Toggle save/unsave. Returns new state."""
    product = db.get(Product, product_id)
    if not product:
        raise HTTPException(404, "Product not found")

    existing = db.query(Favorite).filter(
        Favorite.user_id == current_user.id,
        Favorite.product_id == product_id,
    ).first()

    if existing:
        db.delete(existing)
        product.favorite_count = max(0, (product.favorite_count or 0) - 1)
        db.commit()
        return {"favorited": False, "favorite_count": product.favorite_count}

    db.add(Favorite(user_id=current_user.id, product_id=product_id))
    product.favorite_count = (product.favorite_count or 0) + 1
    db.commit()
    return {"favorited": True, "favorite_count": product.favorite_count}



@router.get("/collections")
async def list_collections(
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    cols = db.query(Collection).filter(Collection.user_id == current_user.id).all()
    return [
        {
            "id": c.id,
            "name": c.name,
            "item_count": len(c.items),
            "created_at": c.created_at.isoformat(),
        }
        for c in cols
    ]


@router.post("/collections", status_code=201)
async def create_collection(
    name: str = Form(...),
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    col = Collection(user_id=current_user.id, name=name)
    db.add(col)
    db.commit()
    db.refresh(col)
    return {"id": col.id, "name": col.name}


@router.post("/collections/{col_id}/add/{product_id}", status_code=201)
async def add_to_collection(
    col_id: int,
    product_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    col = db.get(Collection, col_id)
    if not col or col.user_id != current_user.id:
        raise HTTPException(404, "Collection not found")
    if not db.get(Product, product_id):
        raise HTTPException(404, "Product not found")
    if db.query(CollectionItem).filter(
        CollectionItem.collection_id == col_id,
        CollectionItem.product_id == product_id,
    ).first():
        return {"message": "Already in collection"}
    db.add(CollectionItem(collection_id=col_id, product_id=product_id))
    db.commit()
    return {"message": "Added to collection"}


@router.delete("/collections/{col_id}")
async def delete_collection(
    col_id: int,
    current_user: User = Depends(require_login),
    db: Session = Depends(get_db),
):
    col = db.get(Collection, col_id)
    if not col or col.user_id != current_user.id:
        raise HTTPException(404, "Collection not found")
    db.delete(col)
    db.commit()
    return {"message": "Collection deleted"}
