"""Carga los datos de ejemplo de data/*.json.  python seed.py

Se puede correr varias veces: lo que ya existe no se duplica.
"""
import json
from pathlib import Path

from app import create_app
from app.extensions import db
from app.models import Category, Client, Product, Sale, Supplier
from app.services import apply_contact, create_sale

DATA = Path(__file__).parent / "data"


def load(name: str) -> list[dict]:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def first(model, **filters):
    return db.session.scalars(db.select(model).filter_by(**filters)).first()


def seed() -> None:
    for c in load("categories"):
        if not first(Category, name=c["name"]):
            db.session.add(Category(name=c["name"]))

    for s in load("suppliers"):
        if not first(Supplier, cuit=s["cuit"]):
            supplier = Supplier(name=s["name"], cuit=s["cuit"], website=s.get("website"))
            apply_contact(supplier, s)
            db.session.add(supplier)

    for c in load("clients"):
        if not first(Client, email=c["email"]):
            client = Client(name=c["name"], email=c["email"], dni=c["dni"])
            apply_contact(client, c)
            db.session.add(client)
    db.session.commit()

    for p in load("products"):
        if not first(Product, name=p["name"]):
            db.session.add(Product(
                name=p["name"], brand=p["brand"], price=p["price"], stock=p["stock"],
                category=first(Category, name=p["category"]), supplier=first(Supplier, name=p["supplier"]),
            ))
    db.session.commit()

    if db.session.scalar(db.select(db.func.count(Sale.id))) == 0:
        for s in load("sales"):
            create_sale({
                "date": s["date"],
                "client_id": first(Client, email=s["client"]).id,
                "discount": s["discount"],
                "items": [{"product_id": first(Product, name=i["product"]).id, "quantity": i["quantity"]} for i in s["items"]],
            })

    counts = {m.__tablename__: db.session.scalar(db.select(db.func.count(m.id))) for m in (Category, Supplier, Client, Product, Sale)}
    print("Datos cargados:", ", ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    with create_app().app_context():
        seed()
