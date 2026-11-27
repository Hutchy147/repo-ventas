from datetime import date

from flask import Blueprint, jsonify, request

from .. import services
from ..errors import ApiError, get_json, get_or_404
from ..extensions import db
from ..models import Sale

bp = Blueprint("sales", __name__)


@bp.get("/")
def list_sales():
    """Filtros opcionales: ?client_id=1&from=2025-05-01&to=2025-05-31"""
    query = db.select(Sale).order_by(Sale.date.desc(), Sale.id.desc())
    if (client_id := request.args.get("client_id", type=int)) is not None:
        query = query.where(Sale.client_id == client_id)
    try:
        if since := request.args.get("from"):
            query = query.where(Sale.date >= date.fromisoformat(since))
        if until := request.args.get("to"):
            query = query.where(Sale.date <= date.fromisoformat(until))
    except ValueError:
        raise ApiError("'from' y 'to' tienen que tener formato AAAA-MM-DD") from None
    return jsonify([s.to_dict(with_items=False) for s in db.session.scalars(query)])


@bp.get("/<int:id_>")
def get_sale(id_):
    return jsonify(get_or_404(Sale, id_, "Venta").to_dict())


@bp.post("/")
def create_sale():
    sale = services.create_sale(get_json())
    return jsonify(sale.to_dict()), 201


@bp.put("/<int:id_>")
def update_sale(id_):
    """Reemplaza los renglones: devuelve el stock viejo y descuenta el nuevo."""
    sale = services.update_sale(get_or_404(Sale, id_, "Venta"), get_json())
    return jsonify(sale.to_dict())


@bp.delete("/<int:id_>")
def delete_sale(id_):
    """Anula la venta y devuelve el stock."""
    services.delete_sale(get_or_404(Sale, id_, "Venta"))
    return "", 204
