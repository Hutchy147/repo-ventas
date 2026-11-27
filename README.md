<p align="center"><img src="docs/banner.svg" alt="repo-ventas: API REST de ventas con control de stock" width="100%"></p>

API para gestionar el día a día de un comercio: **productos, stock, clientes,
proveedores, categorías y ventas**. Hecha con Flask y SQLAlchemy, anda con
**MySQL** o con **SQLite** sin configurar nada.

![tests](https://github.com/Hutchy147/repo-ventas/actions/workflows/tests.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3-000000?logo=flask)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2-D71F00)
![MySQL](https://img.shields.io/badge/MySQL-o%20SQLite-4479A1?logo=mysql&logoColor=white)

## 🧾 Lo importante

- **Ventas atómicas:** una venta valida cliente, productos y stock de todos los
  renglones antes de tocar nada. Si un renglón falla, no se descuenta stock de
  ninguno.
- **Los importes los calcula la API** con los precios de la base. El cliente
  solo manda productos, cantidades y el descuento: no puede inventar un precio
  ni un total.
- **Cada renglón guarda el precio del momento:** si mañana cambia el precio del
  producto, las ventas viejas no cambian.
- **Sin vender la última unidad dos veces:** en MySQL, las filas de los
  productos se bloquean (`SELECT … FOR UPDATE`) hasta que termina la venta.
- **Anular o editar una venta devuelve el stock.** Si la edición falla, todo
  queda como estaba.
- **Plata con `Decimal`** (`NUMERIC(12,2)`), nunca `float`.
- **No se borra lo que tiene historia:** un producto vendido, un cliente con
  compras o una categoría con productos devuelven `409`.
- **Errores en JSON** con el código HTTP que corresponde y el detalle del problema.

```http
POST /api/sales/  {"client_id": 1, "items": [{"product_id": 4, "quantity": 99}]}

409 {"error": "Stock insuficiente",
     "details": [{"product_id": 4, "requested": 99, "available": 3}]}
```

## 🏪 Correrlo

```bash
git clone https://github.com/Hutchy147/repo-ventas
cd repo-ventas
python -m venv .venv
.venv\Scripts\activate          # en Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
python seed.py                  # datos de ejemplo
python run.py                   # http://127.0.0.1:5000/api/health
```

Por defecto usa SQLite (`instance/ventas.db`). Para MySQL, copiá `.env.example`
a `.env` y completá `DATABASE_URL`. Las tablas se crean solas al arrancar.

En [`requests.http`](requests.http) hay pedidos listos para probar con REST
Client de VS Code o con Postman.

## 🔌 Endpoints

Todos bajo `/api`. Cada recurso tiene `GET /`, `GET /<id>`, `POST /`, `PUT /<id>`
y `DELETE /<id>`, más lo siguiente:

| Recurso | Extra |
|---|---|
| `/products` | Filtros `?q=`, `?category_id=`, `?supplier_id=`, `?low_stock=5` · `PATCH /<id>/stock` `{"operation": "add"\|"subtract", "quantity": n}` · `PATCH /<id>/price` `{"price": n}` |
| `/sales` | Filtros `?client_id=`, `?from=AAAA-MM-DD`, `?to=` · `PUT` reemplaza los renglones · `DELETE` anula la venta y devuelve el stock |
| `/clients` | Teléfonos (`phones`) y dirección (`address`) en el mismo cuerpo · `GET /<id>` trae sus compras |
| `/suppliers` | Con CUIT, teléfonos y dirección · `GET /<id>` trae sus productos |
| `/categories` | — |

<details>
<summary>Ejemplo: <code>GET /api/sales/2</code></summary>

```json
{
  "id": 2,
  "date": "2025-05-10",
  "client": { "id": 2, "name": "Martín Pérez" },
  "subtotal": 550000.0,
  "discount": 20000.0,
  "total": 530000.0,
  "items": [
    {
      "product": { "id": 2, "name": "Placa de video RTX 4060", "category": "Componentes" },
      "quantity": 1, "unit_price": 520000.0, "subtotal": 520000.0
    },
    {
      "product": { "id": 3, "name": "Mouse inalámbrico", "category": "Periféricos" },
      "quantity": 1, "unit_price": 30000.0, "subtotal": 30000.0
    }
  ]
}
```
</details>

## 🗃️ Modelo de datos

```mermaid
erDiagram
    CATEGORY ||--o{ PRODUCT : agrupa
    SUPPLIER ||--o{ PRODUCT : provee
    CLIENT ||--o{ SALE : compra
    SALE ||--|{ SALE_ITEM : tiene
    PRODUCT ||--o{ SALE_ITEM : "se vende en"
    CLIENT ||--o| ADDRESS : vive
    SUPPLIER ||--o| ADDRESS : "está en"
    CLIENT ||--o{ PHONE : tiene
    SUPPLIER ||--o{ PHONE : tiene
```

## Estructura

```
app/
  __init__.py      create_app(): config, blueprints y errores
  models.py        modelos SQLAlchemy 2 (tipados con Mapped)
  services.py      reglas de negocio: ventas, stock, contacto
  errors.py        ApiError y validaciones
  routes/          un blueprint por recurso
data/              datos de ejemplo en JSON
seed.py            carga data/ (se puede correr varias veces)
tests/             pytest contra SQLite en memoria
```

## ✅ Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

21 tests: importes calculados en la API, rechazo de precios inventados, stock
insuficiente sin efectos parciales, edición y anulación de ventas con devolución
de stock, precio histórico, filtros, validaciones y borrados protegidos.
Corren en cada push con GitHub Actions.

## Historia

Empezó en 2025 como trabajo en equipo de la tecnicatura, con cada módulo
desarrollado en una rama distinta por un integrante: Tomás Muñoz, Leandro
Briceño, Garethjr y yo. Las ramas nunca terminaron de encajar: había modelos con
nombres cruzados y relaciones que no existían, así que la API no llegaba a
arrancar. En 2026 la reescribí sobre el mismo dominio: una sola convención de
nombres, reglas de negocio en un servicio, plata en `Decimal`, transacciones y
tests.
