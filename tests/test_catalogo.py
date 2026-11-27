def test_health(client):
    assert client.get("/api/health").json == {"status": "ok"}


def test_crud_de_producto(client):
    r = client.post("/api/products/", json={"name": "Auriculares", "brand": "JBL", "price": 25000.5,
                                            "category_id": 1, "supplier_id": 1})
    assert r.status_code == 201, r.json
    pid = r.json["id"]
    assert r.json["price"] == 25000.5 and r.json["stock"] == 0
    assert client.put(f"/api/products/{pid}", json={"brand": "Sony"}).json["brand"] == "Sony"
    assert client.delete(f"/api/products/{pid}").status_code == 204
    assert client.get(f"/api/products/{pid}").status_code == 404


def test_producto_valida_categoria_proveedor_y_precio(client):
    base = {"name": "X", "brand": "Y", "price": 10, "category_id": 1, "supplier_id": 1}
    assert client.post("/api/products/", json={**base, "category_id": 99}).status_code == 404
    assert client.post("/api/products/", json={**base, "supplier_id": 99}).status_code == 404
    assert client.post("/api/products/", json={**base, "price": -1}).status_code == 400
    r = client.post("/api/products/", json={"name": "X"})
    assert r.status_code == 400 and set(r.json["details"]) == {"brand", "price", "category_id", "supplier_id"}


def test_ajuste_de_stock(client, product):
    pad = product("Pad XL")
    url = f"/api/products/{pad['id']}/stock"
    assert client.patch(url, json={"operation": "add", "quantity": 7}).json["stock"] == 10
    assert client.patch(url, json={"operation": "subtract", "quantity": 11}).status_code == 409
    assert client.patch(url, json={"operation": "multiply", "quantity": 1}).status_code == 400


def test_filtros_de_productos(client):
    assert [p["name"] for p in client.get("/api/products/?q=logi").json] == ["Mouse inalámbrico"]
    assert {p["name"] for p in client.get("/api/products/?low_stock=5").json} == {"Pad XL", "Placa de video RTX 4060"}
    assert len(client.get("/api/products/?category_id=1").json) == 2


def test_no_se_borra_lo_que_tiene_historia(client, product):
    assert client.delete(f"/api/products/{product('Teclado mecánico')['id']}").status_code == 409
    assert client.delete("/api/clients/1").status_code == 409
    assert client.delete("/api/categories/1").status_code == 409
    assert client.delete("/api/suppliers/1").status_code == 409


def test_cliente_con_contacto(client):
    r = client.post("/api/clients/", json={
        "name": "Ana", "email": "ana@example.com", "dni": "40111222", "phones": ["111", "222"],
        "address": {"street": "Mitre", "number": "10", "district": "Centro"},
    })
    assert r.status_code == 201, r.json
    assert r.json["phones"] == ["111", "222"] and r.json["address"]["street"] == "Mitre"
    cid = r.json["id"]
    r = client.put(f"/api/clients/{cid}", json={"phones": ["333"], "address": None})
    assert r.json["phones"] == ["333"] and r.json["address"] is None
    assert client.delete(f"/api/clients/{cid}").status_code == 204


def test_cliente_valida_email_dni_y_duplicados(client):
    base = {"name": "Ana", "email": "ana@example.com", "dni": "40111222"}
    assert client.post("/api/clients/", json={**base, "email": "no-es-mail"}).status_code == 400
    assert client.post("/api/clients/", json={**base, "dni": "12"}).status_code == 400
    assert client.post("/api/clients/", json={**base, "email": "laura@example.com"}).status_code == 409


def test_categoria_y_proveedor(client):
    assert client.post("/api/categories/", json={"name": "Monitores"}).status_code == 201
    assert client.post("/api/categories/", json={"name": "Monitores"}).status_code == 409
    r = client.post("/api/suppliers/", json={"name": "Nuevo", "cuit": "30-70000000-1", "phones": ["1"]})
    assert r.status_code == 201 and r.json["phones"] == ["1"]
    assert len(client.get("/api/suppliers/1").json["products"]) == 2
