import pytest
from pydantic import ValidationError
from shapely.geometry import Polygon

from app.analysis.layout import LayoutParams, generate_layout


def test_layout_counts_and_no_overlaps():
    room = generate_layout(LayoutParams(width=6.5, length=8.5, rows=6, columns=3))
    assert len(room.people) == 36
    assert sum(o.type == "student_desk" for o in room.objects) == 18
    solids = [Polygon(o.footprint) for o in room.objects if o.type != "door"]
    for i, a in enumerate(solids):
        for b in solids[i + 1 :]:
            assert a.intersection(b).area < 1e-9
    boundary = Polygon(room.boundary).buffer(1e-6)
    assert all(boundary.contains(Polygon(o.footprint)) for o in room.objects)


@pytest.mark.parametrize(
    "bad",
    [
        {"rows": 12, "length": 6},  # no caben las filas
        {"columns": 6, "width": 5},  # no caben las columnas
        {"row_pitch": 0.8, "desk_depth": 0.6},  # sillas contra la fila de atrás
    ],
)
def test_layout_rejects_impossible(bad):
    with pytest.raises(ValidationError):
        LayoutParams(**bad)


def test_layout_api(client):
    r = client.post("/layout", json={"rows": 4, "columns": 2, "seats_per_desk": 1})
    assert r.status_code == 200 and len(r.json()["people"]) == 8
    assert client.post("/layout", json={"rows": 30}).status_code == 422


def test_left_right_seen_facing_the_whiteboard():
    # Mirando a la pizarra (y=0) desde el fondo, la derecha es x bajo.
    room = generate_layout(LayoutParams(width=7, door="front_right", teacher_desk="left"))
    pos = {o.id: Polygon(o.footprint).centroid.x for o in room.objects}
    assert pos["door"] < 1 and pos["teacher_desk"] > 6
