import os

from dotenv import load_dotenv
from flask import Flask, jsonify

from .errors import register_error_handlers
from .extensions import db


def create_app(config: dict | None = None) -> Flask:
    load_dotenv()
    app = Flask(__name__)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL", "sqlite:///ventas.db"),
        JSON_SORT_KEYS=False,
    )
    if config:
        app.config.update(config)
    app.json.sort_keys = False
    app.json.ensure_ascii = False

    db.init_app(app)
    register_error_handlers(app)

    from .routes import categories, clients, products, sales, suppliers

    app.register_blueprint(categories.bp, url_prefix="/api/categories")
    app.register_blueprint(suppliers.bp, url_prefix="/api/suppliers")
    app.register_blueprint(clients.bp, url_prefix="/api/clients")
    app.register_blueprint(products.bp, url_prefix="/api/products")
    app.register_blueprint(sales.bp, url_prefix="/api/sales")

    @app.get("/api/health")
    def health():
        return jsonify(status="ok")

    with app.app_context():
        db.create_all()

    return app
