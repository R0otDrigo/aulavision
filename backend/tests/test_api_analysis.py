def test_analysis_endpoints(client):
    room = client.get("/samples/aula_pequena").json()

    recs = client.post("/recommendations", json=room)
    assert recs.status_code == 200
    assert {"kind", "message", "severity", "target_ids", "estimated_gain_m2"} <= set(recs.json()[0])

    opt = client.post("/optimize", json=room, params={"max_variants": 40}).json()
    assert opt["variants"] and opt["variants"][0]["delta_unsupervised_m2"] < 0
    assert set(opt) == {"baseline", "variants", "evaluated", "compute_ms"}

    room_id = client.post("/rooms", json=room).json()["id"]
    saved = client.post(f"/rooms/{room_id}/optimize", params={"max_variants": 40})
    assert saved.status_code == 200 and saved.json()["variants"]

    rep = client.get(f"/rooms/{room_id}/report")
    assert rep.status_code == 200 and rep.headers["content-type"].startswith("text/html")
    assert room["name"] in rep.text and "<svg" in rep.text

    evil = {**room, "name": '<script>alert("x")</script>'}
    rep = client.post("/report", json=evil)
    assert rep.status_code == 200 and "<script>" not in rep.text
    assert "&lt;script&gt;" in rep.text


def test_analysis_endpoint_errors(client):
    assert client.post("/rooms/nope/optimize").status_code == 404
    assert client.get("/rooms/nope/report").status_code == 404
    assert client.post("/optimize", json={"name": "x"}).status_code == 422
    room = client.get("/samples/aula_pequena").json()
    assert client.post("/optimize", json=room, params={"max_variants": 0}).status_code == 422
