from flask import Blueprint, jsonify

from ..errors import ApiError, get_json, get_or_404, require
from ..extensions import db
from ..models import Category

bp = Blueprint("categories", __name__)


@bp.get("/")
def list_categories():
    return jsonify([c.to_dict() for c in db.session.scalars(db.select(Category).order_by(Category.name))])


@bp.get("/<int:id_>")
def get_category(id_):
    return jsonify(get_or_404(Category, id_, "Categoría").to_dict())


@bp.post("/")
def create_category():
    data = get_json()
    require(data, ["name"])
    category = Category(name=str(data["name"]).strip())
    db.session.add(category)
    db.session.commit()
    return jsonify(category.to_dict()), 201


@bp.put("/<int:id_>")
def update_category(id_):
    category = get_or_404(Category, id_, "Categoría")
    data = get_json()
    require(data, ["name"])
    category.name = str(data["name"]).strip()
    db.session.commit()
    return jsonify(category.to_dict())


@bp.delete("/<int:id_>")
def delete_category(id_):
    category = get_or_404(Category, id_, "Categoría")
    if category.products:
        raise ApiError("La categoría tiene productos: movelos o borralos primero", 409)
    db.session.delete(category)
    db.session.commit()
    return "", 204
