import json
from pathlib import Path

import pytest
from pydantic import ValidationError
from shapely.geometry import Point, Polygon

from app.core.room25d import Room25D

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = sorted((ROOT / "samples").glob("*.json"))
EXPECTED_STUDENTS = {"aula_pequena": 12, "aula_estandar": 30, "aula_en_u": 15, "aula_video": 36}


def test_samples_exist():
    assert {p.stem for p in SAMPLES} == set(EXPECTED_STUDENTS)


@pytest.mark.parametrize("path", SAMPLES, ids=lambda p: p.stem)
def test_sample_is_valid_and_consistent(path):
    room = Room25D.model_validate_json(path.read_text())
    assert len(room.people) == EXPECTED_STUDENTS[path.stem]
    boundary = Polygon(room.boundary)
    solids = [o for o in room.objects if o.type in ("student_desk", "chair", "teacher_desk")]
    for o in room.objects:
        assert boundary.buffer(1e-6).contains(Polygon(o.footprint)), o.id
    # Muebles no se solapan entre sí (solo pueden tocarse).
    for i, a in enumerate(solids):
        for b in solids[i + 1 :]:
            assert Polygon(a.footprint).intersection(Polygon(b.footprint)).area < 1e-9, (a.id, b.id)
    for obs in room.observers:
        assert boundary.contains(Point(obs.position)), obs.id


def test_samples_match_generator():
    from scripts.make_samples import ROOMS

    for name, build in ROOMS.items():
        on_disk = json.loads((ROOT / "samples" / f"{name}.json").read_text())
        assert on_disk == build().model_dump(mode="json"), f"regenera samples: {name}"


BASE = {"name": "t", "boundary": [[0, 0], [4, 0], [4, 4], [0, 4]]}
CHAIR = {
    "id": "c1",
    "type": "chair",
    "footprint": [[1, 1], [1.4, 1], [1.4, 1.4], [1, 1.4]],
    "z_max": 0.85,
}


@pytest.mark.parametrize(
    "patch",
    [
        {"boundary": [[0, 0], [4, 4], [4, 0], [0, 4]]},  # contorno auto-intersectado
        {"objects": [{**CHAIR, "z_min": 1.0}]},  # z_max <= z_min
        {"objects": [CHAIR, CHAIR]},  # id duplicado
        {"people": [{"id": "p", "position": [1, 1], "seat_id": "nope"}]},  # silla inexistente
        {
            "objects": [CHAIR],
            "people": [
                {"id": "p1", "position": [1, 1], "seat_id": "c1"},
                {"id": "p2", "position": [1, 1], "seat_id": "c1"},
            ],
        },
        {"objects": [{**CHAIR, "type": "sofa"}]},  # tipo desconocido
        {"extra_field": 1},  # campos desconocidos prohibidos
        {"analysis_config": {"grid_resolution": 0.001}},  # demasiado fina
        {"analysis_config": {"grid_resolution": 1e308}},  # absurda (antes daba 500)
        {"observers": [{"id": "o", "position": [9, 9]}]},  # fuera del contorno
        {"observers": [{"id": "o", "position": [1, 1], "eye_height": float("nan")}]},
    ],
)
def test_invalid_rooms_rejected(patch):
    with pytest.raises(ValidationError):
        Room25D.model_validate({**BASE, **patch})


def test_defaults():
    room = Room25D.model_validate(BASE)
    assert room.analysis_config.grid_resolution == 0.10
    assert room.units == "m" and room.version == "1.0"


def test_ts_schema_in_sync():
    from scripts.export_schema import SCHEMA_PATH, schema_text

    assert SCHEMA_PATH.read_text() == schema_text(), "corre `make types`"


def test_cost_limit_rejects_dense_grid():
    room = json.loads((ROOT / "samples" / "aula_estandar.json").read_text())
    room["analysis_config"]["grid_resolution"] = 0.02  # 120 k celdas × 93 obstáculos × 2 obs
    with pytest.raises(ValidationError, match="costoso"):
        Room25D.model_validate(room)
