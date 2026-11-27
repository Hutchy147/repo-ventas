import pytest

from app import create_app
from app.extensions import db
from seed import seed


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    with app.app_context():
        seed()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def product(client):
    """Devuelve el producto por nombre, recién leído de la API."""
    def get(name: str) -> dict:
        return next(p for p in client.get("/api/products/").json if p["name"] == name)
    return get
