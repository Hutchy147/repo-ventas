from flask import Blueprint, jsonify

from ..errors import ApiError, get_json, get_or_404, require
from ..extensions import db
from ..models import Supplier
from ..services import apply_contact

bp = Blueprint("suppliers", __name__)
FIELDS = ("name", "cuit", "website")


@bp.get("/")
def list_suppliers():
    return jsonify([s.to_dict() for s in db.session.scalars(db.select(Supplier).order_by(Supplier.name))])


@bp.get("/<int:id_>")
def get_supplier(id_):
    supplier = get_or_404(Supplier, id_, "Proveedor")
    return jsonify({**supplier.to_dict(), "products": [p.to_dict() for p in supplier.products]})


@bp.post("/")
def create_supplier():
    data = get_json()
    require(data, ["name", "cuit"])
    supplier = Supplier(**{f: data.get(f) for f in FIELDS})
    apply_contact(supplier, data)
    db.session.add(supplier)
    db.session.commit()
    return jsonify(supplier.to_dict()), 201


@bp.put("/<int:id_>")
def update_supplier(id_):
    supplier = get_or_404(Supplier, id_, "Proveedor")
    data = get_json()
    for f in FIELDS:
        if f in data:
            setattr(supplier, f, data[f])
    require({"name": supplier.name, "cuit": supplier.cuit}, ["name", "cuit"])
    apply_contact(supplier, data)
    db.session.commit()
    return jsonify(supplier.to_dict())


@bp.delete("/<int:id_>")
def delete_supplier(id_):
    supplier = get_or_404(Supplier, id_, "Proveedor")
    if supplier.products:
        raise ApiError("El proveedor tiene productos asociados", 409)
    db.session.delete(supplier)
    db.session.commit()
    return "", 204
