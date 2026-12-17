from sqlalchemy import String, Integer, Date, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from datetime import date
from .database import Base

class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(primary_key=True)
    sku: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(160))
    marketplace_links: Mapped[list["MarketplaceProduct"]] = relationship(back_populates="product")

class MarketplaceProduct(Base):
    __tablename__ = "marketplace_products"
    __table_args__ = (UniqueConstraint("marketplace", "external_sku"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    marketplace: Mapped[str] = mapped_column(String(24))
    external_sku: Mapped[str] = mapped_column(String(100))
    product: Mapped[Product] = relationship(back_populates="marketplace_links")

class Purchase(Base):
    __tablename__ = "purchases"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    purchase_date: Mapped[date] = mapped_column(Date, index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_cost_kopecks: Mapped[int] = mapped_column(Integer)
    document_number: Mapped[str] = mapped_column(String(64), default="MANUAL")
    product: Mapped[Product] = relationship()

class Sale(Base):
    __tablename__ = "sales"
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    sale_date: Mapped[date] = mapped_column(Date, index=True)
    marketplace: Mapped[str] = mapped_column(String(24))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price_kopecks: Mapped[int] = mapped_column(Integer)
    external_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    product: Mapped[Product] = relationship()

class Expense(Base):
    __tablename__ = "expenses"
    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"), index=True)
    expense_type: Mapped[str] = mapped_column(String(32))
    amount_kopecks: Mapped[int] = mapped_column(Integer)
    sale: Mapped[Sale] = relationship()

class FifoAllocation(Base):
    __tablename__ = "fifo_allocations"
    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"), index=True)
    purchase_id: Mapped[int] = mapped_column(ForeignKey("purchases.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_cost_kopecks: Mapped[int] = mapped_column(Integer)
