import re

from flask import Blueprint, jsonify

from ..errors import ApiError, get_json, get_or_404, require
from ..extensions import db
from ..models import Client
from ..services import apply_contact

bp = Blueprint("clients", __name__)
FIELDS = ("name", "email", "dni")


def _validate(client: Client) -> None:
    require({f: getattr(client, f) for f in FIELDS}, FIELDS)
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", str(client.email)):
        raise ApiError("'email' no es válido")
    if not re.fullmatch(r"\d{7,8}", str(client.dni)):
        raise ApiError("'dni' tiene que tener 7 u 8 dígitos")


@bp.get("/")
def list_clients():
    return jsonify([c.to_dict() for c in db.session.scalars(db.select(Client).order_by(Client.name))])


@bp.get("/<int:id_>")
def get_client(id_):
    client = get_or_404(Client, id_, "Cliente")
    return jsonify({**client.to_dict(), "sales": [s.to_dict(with_items=False) for s in client.sales]})


@bp.post("/")
def create_client():
    data = get_json()
    client = Client(**{f: data.get(f) for f in FIELDS})
    _validate(client)
    apply_contact(client, data)
    db.session.add(client)
    db.session.commit()
    return jsonify(client.to_dict()), 201


@bp.put("/<int:id_>")
def update_client(id_):
    client = get_or_404(Client, id_, "Cliente")
    data = get_json()
    for f in FIELDS:
        if f in data:
            setattr(client, f, data[f])
    _validate(client)
    apply_contact(client, data)
    db.session.commit()
    return jsonify(client.to_dict())


@bp.delete("/<int:id_>")
def delete_client(id_):
    client = get_or_404(Client, id_, "Cliente")
    if client.sales:
        raise ApiError("El cliente tiene ventas registradas: no se puede borrar", 409)
    db.session.delete(client)
    db.session.commit()
    return "", 204
