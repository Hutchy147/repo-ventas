def new_sale(client, items, discount=0, client_id=1):
    return client.post("/api/sales/", json={"client_id": client_id, "discount": discount, "items": items})


def test_el_seed_deja_datos_coherentes(client, product):
    # 20 teclados - 2 vendidos en el seed
    assert product("Teclado mecánico")["stock"] == 18
    sales = client.get("/api/sales/").json
    assert len(sales) == 2
    martin = next(s for s in sales if s["client"]["name"] == "Martín Pérez")
    assert (martin["subtotal"], martin["discount"], martin["total"]) == (550000, 20000, 530000)


def test_venta_calcula_importes_con_precios_de_la_base_y_descuenta_stock(client, product):
    mouse = product("Mouse inalámbrico")
    r = new_sale(client, [{"product_id": mouse["id"], "quantity": 3}], discount=5000)
    assert r.status_code == 201, r.json
    assert r.json["subtotal"] == 90000 and r.json["total"] == 85000
    assert r.json["items"][0]["unit_price"] == 30000
    assert product("Mouse inalámbrico")["stock"] == mouse["stock"] - 3


def test_el_cliente_no_puede_imponer_el_precio(client, product):
    pad = product("Pad XL")
    r = client.post("/api/sales/", json={
        "client_id": 1, "items": [{"product_id": pad["id"], "quantity": 1, "unit_price": 1}], "total": 1,
    })
    assert r.json["total"] == 15000


def test_stock_insuficiente_no_toca_nada(client, product):
    pad, mouse = product("Pad XL"), product("Mouse inalámbrico")
    r = new_sale(client, [{"product_id": mouse["id"], "quantity": 1}, {"product_id": pad["id"], "quantity": 99}])
    assert r.status_code == 409
    assert r.json["details"] == [{"product_id": pad["id"], "requested": 99, "available": 3}]
    assert product("Mouse inalámbrico")["stock"] == mouse["stock"]  # la venta entera se descarta


def test_mismo_producto_en_dos_renglones_se_suma_para_validar_stock(client, product):
    pad = product("Pad XL")  # stock 3
    r = new_sale(client, [{"product_id": pad["id"], "quantity": 2}, {"product_id": pad["id"], "quantity": 2}])
    assert r.status_code == 409


def test_descuento_mayor_al_subtotal_se_rechaza(client, product):
    pad = product("Pad XL")
    r = new_sale(client, [{"product_id": pad["id"], "quantity": 1}], discount=999999)
    assert r.status_code == 400
    assert product("Pad XL")["stock"] == 3


def test_validaciones_de_entrada(client):
    assert new_sale(client, []).status_code == 400
    assert new_sale(client, [{"product_id": 1, "quantity": 0}]).status_code == 400
    assert new_sale(client, [{"product_id": 1, "quantity": "2"}]).status_code == 400
    assert new_sale(client, [{"product_id": 999, "quantity": 1}]).status_code == 404
    assert new_sale(client, [{"product_id": 1, "quantity": 1}], client_id=999).status_code == 404
    assert client.post("/api/sales/", data="no es json").status_code == 400


def test_anular_venta_devuelve_el_stock(client, product):
    teclado = product("Teclado mecánico")
    sale = new_sale(client, [{"product_id": teclado["id"], "quantity": 5}]).json
    assert product("Teclado mecánico")["stock"] == teclado["stock"] - 5
    assert client.delete(f"/api/sales/{sale['id']}").status_code == 204
    assert product("Teclado mecánico")["stock"] == teclado["stock"]
    assert client.get(f"/api/sales/{sale['id']}").status_code == 404


def test_editar_venta_reemplaza_renglones_y_ajusta_stock(client, product):
    teclado, mouse = product("Teclado mecánico"), product("Mouse inalámbrico")
    sale = new_sale(client, [{"product_id": teclado["id"], "quantity": 4}]).json
    r = client.put(f"/api/sales/{sale['id']}", json={"items": [{"product_id": mouse["id"], "quantity": 2}]})
    assert r.status_code == 200, r.json
    assert product("Teclado mecánico")["stock"] == teclado["stock"]
    assert product("Mouse inalámbrico")["stock"] == mouse["stock"] - 2
    assert r.json["total"] == 60000


def test_editar_venta_que_falla_no_pierde_el_stock_devuelto(client, product):
    teclado = product("Teclado mecánico")
    sale = new_sale(client, [{"product_id": teclado["id"], "quantity": 4}]).json
    r = client.put(f"/api/sales/{sale['id']}", json={"items": [{"product_id": teclado["id"], "quantity": 999}]})
    assert r.status_code == 409
    assert product("Teclado mecánico")["stock"] == teclado["stock"] - 4  # quedó como antes del PUT
    assert len(client.get(f"/api/sales/{sale['id']}").json["items"]) == 1


def test_la_venta_guarda_el_precio_del_momento(client, product):
    pad = product("Pad XL")
    sale = new_sale(client, [{"product_id": pad["id"], "quantity": 1}]).json
    client.patch(f"/api/products/{pad['id']}/price", json={"price": 99999})
    assert client.get(f"/api/sales/{sale['id']}").json["total"] == 15000


def test_filtrar_ventas(client):
    assert len(client.get("/api/sales/?client_id=1").json) == 1
    assert len(client.get("/api/sales/?from=2025-05-10").json) == 1
    assert client.get("/api/sales/?from=ayer").status_code == 400
