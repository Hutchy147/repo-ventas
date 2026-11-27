from flask import Blueprint, jsonify, request

from ..errors import ApiError, as_int, as_money, get_json, get_or_404, require
from ..extensions import db
from ..models import Category, Product, SaleItem, Supplier

bp = Blueprint("products", __name__)


def _apply(product: Product, data: dict) -> None:
    for f in ("name", "brand"):
        if f in data:
            setattr(product, f, str(data[f]).strip())
    if "price" in data:
        product.price = as_money(data["price"], "price")
    if "stock" in data:
        product.stock = as_int(data["stock"], "stock", minimum=0)
    if "category_id" in data:
        product.category = get_or_404(Category, as_int(data["category_id"], "category_id"), "Categoría")
    if "supplier_id" in data:
        product.supplier = get_or_404(Supplier, as_int(data["supplier_id"], "supplier_id"), "Proveedor")


@bp.get("/")
def list_products():
    """Filtros opcionales: ?q=texto&category_id=1&supplier_id=1&low_stock=5"""
    query = db.select(Product).order_by(Product.name)
    if q := request.args.get("q"):
        query = query.where(Product.name.ilike(f"%{q}%") | Product.brand.ilike(f"%{q}%"))
    for arg, column in (("category_id", Product.category_id), ("supplier_id", Product.supplier_id)):
        if (value := request.args.get(arg, type=int)) is not None:
            query = query.where(column == value)
    if (low := request.args.get("low_stock", type=int)) is not None:
        query = query.where(Product.stock <= low)
    return jsonify([p.to_dict() for p in db.session.scalars(query)])


@bp.get("/<int:id_>")
def get_product(id_):
    return jsonify(get_or_404(Product, id_, "Producto").to_dict())


@bp.post("/")
def create_product():
    data = get_json()
    require(data, ["name", "brand", "price", "category_id", "supplier_id"])
    product = Product(stock=0)
    with db.session.no_autoflush:
        _apply(product, data)
    db.session.add(product)
    db.session.commit()
    return jsonify(product.to_dict()), 201


@bp.put("/<int:id_>")
def update_product(id_):
    product = get_or_404(Product, id_, "Producto")
    _apply(product, get_json())
    db.session.commit()
    return jsonify(product.to_dict())


@bp.patch("/<int:id_>/stock")
def adjust_stock(id_):
    """{"operation": "add" | "subtract", "quantity": 5}: entrada de mercadería o ajuste."""
    product = get_or_404(Product, id_, "Producto")
    data = get_json()
    quantity = as_int(data.get("quantity"), "quantity", minimum=1)
    operation = data.get("operation")
    if operation == "add":
        product.stock += quantity
    elif operation == "subtract":
        if product.stock < quantity:
            raise ApiError("Stock insuficiente", 409, details={"available": product.stock})
        product.stock -= quantity
    else:
        raise ApiError("'operation' tiene que ser 'add' o 'subtract'")
    db.session.commit()
    return jsonify(product.to_dict())


@bp.patch("/<int:id_>/price")
def change_price(id_):
    product = get_or_404(Product, id_, "Producto")
    product.price = as_money(get_json().get("price"), "price")
    db.session.commit()
    return jsonify(product.to_dict())


@bp.delete("/<int:id_>")
def delete_product(id_):
    product = get_or_404(Product, id_, "Producto")
    if db.session.scalar(db.select(SaleItem.id).where(SaleItem.product_id == id_).limit(1)):
        raise ApiError("El producto aparece en ventas: no se puede borrar", 409)
    db.session.delete(product)
    db.session.commit()
    return "", 204
