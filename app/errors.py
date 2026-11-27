"""Errores de la API: siempre JSON, con un mensaje claro y el código HTTP correcto."""
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable

from flask import Flask, jsonify, request
from sqlalchemy.exc import IntegrityError
from werkzeug.exceptions import HTTPException

from .extensions import db


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400, details: Any = None):
        super().__init__(message)
        self.message, self.status, self.details = message, status, details


class NotFound(ApiError):
    def __init__(self, what: str, id_: Any):
        super().__init__(f"{what} {id_} no existe", 404)


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ApiError)
    def api_error(e: ApiError):
        db.session.rollback()
        body = {"error": e.message}
        if e.details is not None:
            body["details"] = e.details
        return jsonify(body), e.status

    @app.errorhandler(IntegrityError)
    def integrity_error(e: IntegrityError):
        db.session.rollback()
        return jsonify(error="El dato choca con uno existente (duplicado o en uso)"), 409

    @app.errorhandler(HTTPException)
    def http_error(e: HTTPException):
        return jsonify(error=e.description), e.code


# -- helpers de validación ----------------------------------------------------

def get_json() -> dict:
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ApiError("El cuerpo tiene que ser un objeto JSON")
    return data


def require(data: dict, fields: Iterable[str]) -> None:
    missing = [f for f in fields if data.get(f) in (None, "")]
    if missing:
        raise ApiError("Faltan campos obligatorios", details=missing)


def as_int(value: Any, field: str, minimum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ApiError(f"'{field}' tiene que ser un entero")
    if minimum is not None and value < minimum:
        raise ApiError(f"'{field}' tiene que ser ≥ {minimum}")
    return value


def as_money(value: Any, field: str) -> Decimal:
    if isinstance(value, bool):
        raise ApiError(f"'{field}' tiene que ser un número")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ApiError(f"'{field}' tiene que ser un número") from None
    if not amount.is_finite() or amount < 0:
        raise ApiError(f"'{field}' tiene que ser un número ≥ 0")
    return amount.quantize(Decimal("0.01"))


def get_or_404(model, id_: int, what: str):
    obj = db.session.get(model, id_)
    if obj is None:
        raise NotFound(what, id_)
    return obj
