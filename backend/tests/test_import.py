"""Importadores: escaneo sintético (GLB/PLY), RoomPlan JSON y entradas inválidas."""

import json
import time
from pathlib import Path

import pytest
from shapely.geometry import Polygon

from app.core.room25d import Room25D
from app.importers import import_file
from scripts import make_synthetic_scan as synth

SCANS = Path(__file__).resolve().parents[2] / "samples" / "scans"


def match_rate(result: Room25D, truth: Room25D) -> float:
    """% de objetos del ground truth emparejados 1:1 con un objeto del mismo tipo e IoU ≥ 0.5."""
    used: set[int] = set()
    for g in truth.objects:
        gp = Polygon(g.footprint)
        best = (0.0, -1)
        for i, o in enumerate(result.objects):
            if o.type == g.type and i not in used:
                pp = Polygon(o.footprint)
                best = max(best, (gp.intersection(pp).area / gp.union(pp).area, i))
        if best[0] >= 0.5:
            used.add(best[1])
    return len(used) / len(truth.objects)


@pytest.fixture(scope="module")
def truth() -> Room25D:
    return Room25D.model_validate_json((SCANS / "ground_truth.json").read_text())


def test_committed_ground_truth_matches_generator(truth):
    assert truth == synth.ground_truth()


@pytest.mark.parametrize("name", ["aula_sintetica.glb", "aula_sintetica.ply"])
def test_synthetic_scan_classification(name, truth):
    t = time.perf_counter()
    room = import_file(name, (SCANS / name).read_bytes())
    elapsed = time.perf_counter() - t
    rate = match_rate(room, truth)
    print(f"{name}: {rate:.1%} emparejados en {elapsed:.2f} s")
    assert rate >= 0.9
    Room25D.model_validate(room.model_dump())
    assert room.boundary == [(0, 0), (8, 0), (8, 6), (0, 6)]
    chairs = [o for o in room.objects if o.type == "chair"]
    assert chairs and all(o.seat_slot for o in chairs)
    # Los alumnos miran a la pizarra (y = 0 → 270°).
    assert all(abs(o.seat_slot.facing_deg - 270) < 25 for o in chairs if o.seat_slot)
    assert all(o.confidence is not None for o in room.objects)
    assert not room.people and not room.observers


def test_chairs_touching_desks_are_split():
    # Silla pegada a la mesa (sin hueco): DBSCAN las une y se separan con eps/2.
    old = synth.GAP
    synth.GAP = 0.0
    try:
        glb, truth = synth.make_glb(), synth.ground_truth()
    finally:
        synth.GAP = old
    assert match_rate(import_file("pegadas.glb", glb), truth) >= 0.9


def test_roomplan_example(truth):
    room = import_file("roomplan_example.json", (SCANS / "roomplan_example.json").read_bytes())
    types = [o.type for o in room.objects]
    assert types.count("wall") == 4 and types.count("chair") == 20
    assert {"door", "window", "teacher_desk", "shelf"} <= set(types)
    assert Polygon(room.boundary).equals(Polygon([(0, 0), (8, 0), (8, 6), (0, 6)]))
    # RoomPlan no detecta pizarras ni columnas: el resto debe coincidir.
    rest = truth.model_copy(
        update={"objects": [o for o in truth.objects if o.type not in ("whiteboard", "column")]}
    )
    assert match_rate(room, rest) == 1.0
    chair = next(o for o in room.objects if o.type == "chair")
    assert chair.seat_slot and chair.seat_slot.facing_deg == pytest.approx(270, abs=1)
    door = next(o for o in room.objects if o.type == "door")
    assert not door.blocks_vision and door.z_min == pytest.approx(0, abs=0.01)
    window = next(o for o in room.objects if o.type == "window")
    assert window.z_min == pytest.approx(1.0, abs=0.01)


def test_roomplan_big_table_is_teacher_desk():
    doc = synth.make_roomplan()
    doc["objects"] = [o for o in doc["objects"] if o["dimensions"][0] > 1]
    room = import_file("x.json", json.dumps(doc).encode())
    assert [o.type for o in room.objects if o.type.endswith("desk")] == ["teacher_desk"]


@pytest.mark.parametrize(
    ("name", "data", "msg"),
    [
        ("a.glb", b"esto no es un glb", "No se pudo leer"),
        ("a.ply", b"ply\nbasura", "No se pudo leer"),
        ("a.json", b"{no json", "JSON"),
        ("a.json", b'{"objects": []}', "RoomPlan"),
        ("a.json", b'{"walls": [{"category": "wall"}]}', r"walls\[0\]"),
        ("a.json", b'{"walls": []}', "paredes"),
        ("a.usdz", b"PK\x03\x04", "USDZ"),
        ("a.exe", b"MZ", "no soportado"),
        ("a.glb", b"", "vacío"),
        (
            "a.gltf",
            json.dumps({"asset": {"version": "2.0"}, "buffers": [{"uri": "/etc/passwd"}]}).encode(),
            "externos",
        ),
    ],
)
def test_invalid_files(name, data, msg):
    with pytest.raises(ValueError, match=msg):
        import_file(name, data)


def test_too_small_point_cloud():
    ply = synth.make_ply(n=300)
    with pytest.raises(ValueError):
        import_file("poco.ply", ply)
