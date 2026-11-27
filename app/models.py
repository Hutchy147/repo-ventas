from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .extensions import db

Money = Numeric(12, 2)


def now() -> datetime:
    return datetime.now(timezone.utc)


def money(value: Decimal) -> float:
    return float(value)


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(default=now)
    updated_at: Mapped[datetime] = mapped_column(default=now, onupdate=now)


class Category(Timestamps, db.Model):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    products: Mapped[list["Product"]] = relationship(back_populates="category")

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "products": len(self.products)}


class Address(db.Model):
    """Dirección de un cliente o de un proveedor (una de las dos FK)."""
    __tablename__ = "addresses"
    id: Mapped[int] = mapped_column(primary_key=True)
    street: Mapped[str] = mapped_column(String(100))
    number: Mapped[str] = mapped_column(String(10))
    apartment: Mapped[str | None] = mapped_column(String(10))
    district: Mapped[str] = mapped_column(String(50))
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"), unique=True)
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id", ondelete="CASCADE"), unique=True)

    def to_dict(self) -> dict:
        return {"street": self.street, "number": self.number, "apartment": self.apartment, "district": self.district}


class Phone(db.Model):
    __tablename__ = "phones"
    id: Mapped[int] = mapped_column(primary_key=True)
    number: Mapped[str] = mapped_column(String(30))
    client_id: Mapped[int | None] = mapped_column(ForeignKey("clients.id", ondelete="CASCADE"))
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id", ondelete="CASCADE"))


class Contact:
    """Lo que comparten clientes y proveedores: teléfonos y dirección."""

    def contact_dict(self) -> dict:
        return {
            "phones": [p.number for p in self.phones],
            "address": self.address.to_dict() if self.address else None,
        }


class Supplier(Timestamps, Contact, db.Model):
    __tablename__ = "suppliers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    cuit: Mapped[str] = mapped_column(String(13), unique=True)
    website: Mapped[str | None] = mapped_column(String(300))
    phones: Mapped[list[Phone]] = relationship(cascade="all, delete-orphan")
    address: Mapped[Address | None] = relationship(cascade="all, delete-orphan")
    products: Mapped[list["Product"]] = relationship(back_populates="supplier")

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "cuit": self.cuit, "website": self.website, **self.contact_dict()}


class Client(Timestamps, Contact, db.Model):
    __tablename__ = "clients"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    dni: Mapped[str] = mapped_column(String(8), unique=True)
    phones: Mapped[list[Phone]] = relationship(cascade="all, delete-orphan")
    address: Mapped[Address | None] = relationship(cascade="all, delete-orphan")
    sales: Mapped[list["Sale"]] = relationship(back_populates="client")

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "email": self.email, "dni": self.dni, **self.contact_dict()}


class Product(Timestamps, db.Model):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("stock >= 0", name="ck_products_stock"),
        CheckConstraint("price >= 0", name="ck_products_price"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    brand: Mapped[str] = mapped_column(String(100))
    price: Mapped[Decimal] = mapped_column(Money)
    stock: Mapped[int] = mapped_column(default=0)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"))
    supplier_id: Mapped[int] = mapped_column(ForeignKey("suppliers.id"))
    category: Mapped[Category] = relationship(back_populates="products")
    supplier: Mapped[Supplier] = relationship(back_populates="products")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "brand": self.brand, "price": money(self.price), "stock": self.stock,
            "category": {"id": self.category.id, "name": self.category.name},
            "supplier": {"id": self.supplier.id, "name": self.supplier.name},
        }


class Sale(Timestamps, db.Model):
    __tablename__ = "sales"
    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[date]
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    subtotal: Mapped[Decimal] = mapped_column(Money)
    discount: Mapped[Decimal] = mapped_column(Money, default=Decimal("0"))
    total: Mapped[Decimal] = mapped_column(Money)
    client: Mapped[Client] = relationship(back_populates="sales")
    items: Mapped[list["SaleItem"]] = relationship(back_populates="sale", cascade="all, delete-orphan")

    def to_dict(self, with_items: bool = True) -> dict:
        data = {
            "id": self.id, "date": self.date.isoformat(),
            "client": {"id": self.client.id, "name": self.client.name},
            "subtotal": money(self.subtotal), "discount": money(self.discount), "total": money(self.total),
        }
        if with_items:
            data["items"] = [i.to_dict() for i in self.items]
        return data


class SaleItem(db.Model):
    """Renglón de una venta. Guarda el precio del momento: si después el
    producto cambia de precio, la venta no cambia."""
    __tablename__ = "sale_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_sale_items_quantity"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id", ondelete="CASCADE"))
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    quantity: Mapped[int]
    unit_price: Mapped[Decimal] = mapped_column(Money)
    subtotal: Mapped[Decimal] = mapped_column(Money)
    sale: Mapped[Sale] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()

    def to_dict(self) -> dict:
        return {
            "product": {"id": self.product.id, "name": self.product.name, "category": self.product.category.name},
            "quantity": self.quantity, "unit_price": money(self.unit_price), "subtotal": money(self.subtotal),
        }
