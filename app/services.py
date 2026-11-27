"""Reglas de negocio que no son un simple CRUD."""
from datetime import date
from decimal import Decimal

from .errors import ApiError, as_int, as_money, get_or_404, require
from .extensions import db
from .models import Address, Client, Phone, Product, Sale, SaleItem

ADDRESS_FIELDS = ("street", "number", "district")


# -- teléfonos y dirección (clientes y proveedores) ---------------------------

def apply_contact(entity, data: dict) -> None:
    """Reemplaza teléfonos y dirección si vienen en el cuerpo."""
    if "phones" in data:
        phones = data["phones"] or []
        if not isinstance(phones, list) or not all(isinstance(p, str) and p.strip() for p in phones):
            raise ApiError("'phones' tiene que ser una lista de textos")
        entity.phones = [Phone(number=p.strip()) for p in phones]
    if "address" in data:
        addr = data["address"]
        if addr is None:
            entity.address = None
            return
        if not isinstance(addr, dict):
            raise ApiError("'address' tiene que ser un objeto")
        require(addr, ADDRESS_FIELDS)
        if entity.address is None:
            entity.address = Address(street="", number="", district="")
        for field in (*ADDRESS_FIELDS, "apartment"):
            setattr(entity.address, field, addr.get(field))


# -- ventas -------------------------------------------------------------------

def _parse_items(raw) -> dict[int, int]:
    """[{product_id, quantity}, ...] -> {product_id: cantidad total}."""
    if not isinstance(raw, list) or not raw:
        raise ApiError("'items' tiene que ser una lista con al menos un producto")
    wanted: dict[int, int] = {}
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ApiError(f"items[{i}] tiene que ser un objeto")
        pid = as_int(item.get("product_id"), f"items[{i}].product_id")
        qty = as_int(item.get("quantity"), f"items[{i}].quantity", minimum=1)
        wanted[pid] = wanted.get(pid, 0) + qty
    return wanted


def _restore_stock(sale: Sale) -> None:
    for item in sale.items:
        item.product.stock += item.quantity


def _fill_sale(sale: Sale, data: dict) -> None:
    """Valida todo, descuenta stock y calcula los importes. Los precios salen
    de la base, nunca del cliente."""
    require(data, ("client_id", "items"))
    sale.client = get_or_404(Client, as_int(data["client_id"], "client_id"), "Cliente")
    try:
        sale.date = date.fromisoformat(data["date"]) if data.get("date") else date.today()
    except (TypeError, ValueError):
        raise ApiError("'date' tiene que tener formato AAAA-MM-DD") from None

    wanted = _parse_items(data["items"])
    # with_for_update bloquea las filas en MySQL hasta el commit: dos ventas
    # simultáneas no pueden vender la misma última unidad.
    products = {
        p.id: p for p in db.session.scalars(
            db.select(Product).where(Product.id.in_(wanted)).with_for_update()
        )
    }
    missing = sorted(set(wanted) - set(products))
    if missing:
        raise ApiError("Hay productos que no existen", 404, details=missing)
    short = [
        {"product_id": pid, "requested": qty, "available": products[pid].stock}
        for pid, qty in wanted.items() if products[pid].stock < qty
    ]
    if short:
        raise ApiError("Stock insuficiente", 409, details=short)

    sale.items = []
    subtotal = Decimal("0")
    for pid, qty in wanted.items():
        product = products[pid]
        line = product.price * qty
        sale.items.append(SaleItem(product=product, quantity=qty, unit_price=product.price, subtotal=line))
        product.stock -= qty
        subtotal += line

    discount = as_money(data.get("discount", 0), "discount")
    if discount > subtotal:
        raise ApiError("El descuento no puede superar el subtotal")
    sale.subtotal, sale.discount, sale.total = subtotal, discount, subtotal - discount


def create_sale(data: dict) -> Sale:
    sale = Sale()
    with db.session.no_autoflush:  # la venta todavía está incompleta
        _fill_sale(sale, data)
    db.session.add(sale)
    db.session.commit()
    return sale


def update_sale(sale: Sale, data: dict) -> Sale:
    """Devuelve el stock de los renglones viejos y aplica los nuevos, todo en
    una transacción: si algo falla, no cambia nada."""
    _restore_stock(sale)
    db.session.flush()
    with db.session.no_autoflush:
        _fill_sale(sale, {"date": sale.date.isoformat(), "client_id": sale.client_id, **data})
    db.session.commit()
    return sale


def delete_sale(sale: Sale) -> None:
    _restore_stock(sale)
    db.session.delete(sale)
    db.session.commit()
