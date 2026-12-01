import time
from pathlib import Path

from app.analysis.optimizer import optimize
from app.analysis.recommendations import recommendations
from app.analysis.report import render_report
from app.core.room25d import Room25D
from app.engine import analyze

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def _box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _shelf_room() -> Room25D:
    """6×6 m, profesor al frente mirando al fondo, una estantería alta delante de un alumno."""
    return Room25D(
        name="caso a mano",
        boundary=_box(0, 0, 6, 6),
        objects=[
            {"id": "shelf", "type": "shelf", "footprint": _box(2.5, 2.0, 3.5, 2.3), "z_max": 2.0},
            {
                "id": "desk",
                "type": "student_desk",
                "footprint": _box(2.7, 3.5, 3.3, 3.9),
                "z_max": 0.75,
            },
        ],
        people=[{"id": "st_1", "position": (3.0, 4.2)}],
        observers=[{"id": "prof", "position": (3.0, 0.5), "facing_deg": 90}],
    )


def test_recommendations_hand_built():
    room = _shelf_room()
    res = analyze(room)
    recs = recommendations(room, res)
    by_kind = {r.kind: r for r in recs}
    student = by_kind["student_at_risk"]
    assert student.target_ids[:2] == ["st_1", "desk"]
    assert "shelf" in student.target_ids and "lo tapan shelf" in student.message
    shelf = by_kind["occluder"]
    assert shelf.target_ids == ["shelf"] and shelf.estimated_gain_m2
    assert shelf.estimated_gain_m2 > 0.5
    assert "La estantería 'shelf'" in shelf.message
    move = by_kind["observer"]
    assert move.estimated_gain_m2 and move.estimated_gain_m2 > 0
    for r in recs:
        print(r.severity, r.message)


def test_recommendations_without_observers():
    room = _shelf_room().model_copy(update={"observers": []})
    recs = recommendations(room, analyze(room))
    assert [r.severity for r in recs] == ["critical"]


def test_optimizer_improves_standard_room():
    room = Room25D.model_validate_json((SAMPLES / "aula_estandar.json").read_text())
    t0 = time.perf_counter()
    res = optimize(room)
    elapsed = time.perf_counter() - t0
    base, best = res.baseline, res.variants[0]
    print(
        f"\naula_estandar: zona ciega {base.unsupervised_fraction:.1%} -> "
        f"{best.summary.unsupervised_fraction:.1%} ({best.delta_unsupervised_m2:+.2f} m²), "
        f"{res.evaluated} variantes en {elapsed:.2f} s\n  {best.description}"
    )
    assert best.summary.unsupervised_fraction < base.unsupervised_fraction - 0.1
    assert best.delta_unsupervised_m2 < 0 and best.explanation
    assert 1 <= len(res.variants) <= 3
    fr = [v.summary.unsupervised_fraction for v in res.variants]
    assert fr == sorted(fr)
    # la variante es un salón válido y su resumen es el del motor
    again = analyze(Room25D.model_validate(best.room.model_dump()))
    assert again.summary.unsupervised_area_m2 == best.summary.unsupervised_area_m2
    assert elapsed < 15


def test_optimizer_keeps_objects_inside_and_apart():
    from shapely.geometry import Point, Polygon

    room = Room25D.model_validate_json((SAMPLES / "aula_estandar.json").read_text())
    res = optimize(room, max_variants=60)
    boundary = Polygon(room.boundary)
    for v in res.variants:
        desk = next(o for o in v.room.objects if o.type == "teacher_desk")
        assert boundary.contains(Polygon(desk.footprint))
        for ob in v.room.observers:
            assert boundary.contains(Point(ob.position))


def test_report_escapes_user_text():
    room = _shelf_room().model_copy(update={"name": "<script>alert(1)</script>"})
    html = render_report(room)
    assert "<script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "<svg" in html and "Imprimir / guardar como PDF" in html
