def test_samples_crud_and_auto_seat(client):
    assert set(client.get("/samples").json()) == {
        "aula_pequena",
        "aula_estandar",
        "aula_en_u",
        "aula_video",
    }
    room = client.get("/samples/aula_pequena").json()
    assert client.get("/samples/nope").status_code == 404

    room_id = client.post("/rooms", json=room).json()["id"]
    assert client.get(f"/rooms/{room_id}").json()["name"] == room["name"]
    assert client.get("/rooms").json() == [{"id": room_id, "name": room["name"]}]

    room["people"] = []
    assert client.put(f"/rooms/{room_id}", json=room).status_code == 200
    seated = client.post(f"/rooms/{room_id}/auto-seat").json()
    assert len(seated["people"]) == 12
    assert len(client.get(f"/rooms/{room_id}").json()["people"]) == 12
    # idempotente: no sienta dos veces
    assert len(client.post("/auto-seat", json=seated).json()["people"]) == 12


def test_errors(client):
    assert client.get("/rooms/nope").status_code == 404
    assert client.get("/rooms/..%2F..%2Fetc").status_code == 404
    assert client.post("/rooms", json={"name": "x", "boundary": [[0, 0]]}).status_code == 422
    tri = {"name": "x", "boundary": [[0, 0], [1, 0], [1, 1]]}
    assert client.put("/rooms/abc", json=tri).status_code == 404


def test_optimize_rejects_expensive_rooms(client):
    room = client.get("/samples/aula_estandar").json()
    room["analysis_config"]["grid_resolution"] = 0.05  # válido para analizar, caro para optimizar
    assert client.post("/analyze", json=room).status_code == 200
    assert client.post("/optimize", json=room).status_code == 422
    assert client.post("/report", json=room).status_code == 422


def test_nan_is_422_not_500(client):
    body = (
        '{"name": "x", "boundary": [[0,0],[1,0],[1,1]], "analysis_config": {"target_height": NaN}}'
    )
    r = client.post("/analyze", content=body, headers={"content-type": "application/json"})
    assert r.status_code == 422
