from pathlib import Path

SCANS = Path(__file__).resolve().parents[2] / "samples" / "scans"


def test_import_glb(client):
    data = (SCANS / "aula_sintetica.glb").read_bytes()
    r = client.post("/import", files={"file": ("aula.glb", data, "model/gltf-binary")})
    assert r.status_code == 200, r.text
    objs = r.json()["objects"]
    assert len(objs) >= 40 and all(o["confidence"] is not None for o in objs)


def test_import_invalid(client):
    r = client.post("/import", files={"file": ("x.glb", b"basura", "model/gltf-binary")})
    assert r.status_code == 422
