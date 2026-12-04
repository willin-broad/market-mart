import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _pk():
    return BigInteger().with_variant(Integer, "sqlite")


class ListingCondition(str, enum.Enum):
    new = "New"
    used = "Used"
    refurbished = "Refurbished"


class ListingStatus(str, enum.Enum):
    active = "Active"
    sold = "Sold"
    draft = "Draft"
    hidden = "Hidden"

#add more currencies and categories

LISTING_CATEGORIES = [
    "Electronics", "Fashion", "Home & Garden", "Books", "Art & Crafts",
    "Sports", "Vehicles", "Services", "Food & Beverages", "Other",
]


class Product(Base):
    __tablename__ = "products"

    #foreighn keys
    
    id: Mapped[int] = mapped_column(_pk(), primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), 
        nullable=False, 
        index=True
    )
    product_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    product_description: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    brand: Mapped[str | None] = mapped_column(String(100), nullable=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1)

    product_image: Mapped[str | None] = mapped_column(String(500), nullable=True)
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    category: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    condition: Mapped[ListingCondition] = mapped_column(
        SAEnum(ListingCondition), 
        default=ListingCondition.new
    )
    location: Mapped[str | None] = mapped_column(String(200), nullable=True)
    tags: Mapped[str | None] = mapped_column(String(500), nullable=True)

    status: Mapped[ListingStatus] = mapped_column(
        SAEnum(ListingStatus), 
        default=ListingStatus.active, 
        index=True
    )
    is_negotiable: Mapped[bool] = mapped_column(Boolean, default=False)
    delivery_available: Mapped[bool] = mapped_column(Boolean, default=False)

    view_count: Mapped[int] = mapped_column(Integer, default=0)
    favorite_count: Mapped[int] = mapped_column(Integer, default=0)
    is_featured: Mapped[bool] = mapped_column(Boolean, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)

    #relationships
    user: Mapped["User"] = relationship("User", back_populates="products")
    transactions: Mapped[list["Transaction"]] = relationship(
        "Transaction", 
        back_populates="product"
    )
    images: Mapped[list["ProductImage"]] = relationship(
        "ProductImage",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductImage.sort_order"
    )


class ProductImage(Base):
    #image url
    __tablename__ = "product_images"

    id: Mapped[int] = mapped_column(_pk(), primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    image_path: Mapped[str] = mapped_column(String(500), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)

    product: Mapped["Product"] = relationship("Product", back_populates="images")


from app.models.user import User  # noqa: E402, F401
from app.models.payment import Transaction  # noqa: E402, F401
