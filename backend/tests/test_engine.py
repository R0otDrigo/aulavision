"""Tests del motor de visibilidad 2.5D (y concordancia con el modo 3D)."""

import json
import time
from pathlib import Path

import numpy as np
import pytest
from shapely.geometry import Polygon
from shapely.geometry import box as shp_box

from app.core.room25d import AnalysisConfig, Observer, Person, Room25D, RoomObject, SeatSlot
from app.engine import analyze
from scripts.make_samples import rect, rows_room

SAMPLES = Path(__file__).resolve().parents[2] / "samples"


def grid(result) -> np.ndarray:
    vals = result.visibility_grid.values
    return np.array([[np.nan if v is None else v for v in row] for row in vals])


def value_at(result, x: float, y: float) -> float | None:
    g = result.visibility_grid
    col = int((x - g.origin[0]) // g.resolution)
    row = int((y - g.origin[1]) // g.resolution)
    return g.values[row][col]


def box(id_: str, x0, y0, x1, y1, z_max, z_min=0.0) -> RoomObject:
    return RoomObject(
        id=id_, type="other", footprint=rect(x0, y0, x1, y1), z_min=z_min, z_max=z_max
    )


def corridor(objects=(), people=(), observers=None, res=0.5, length=4.0) -> Room25D:
    """Pasillo de length×0.5 m: una fila de celdas con centros en y=0.25.
    Observador por defecto en (0, 0.25), ojo a 1.65 m, mirando a +X."""
    return Room25D(
        name="corredor",
        boundary=rect(0, 0, length, 0.5),
        objects=list(objects),
        people=list(people),
        observers=observers or [Observer(id="t", position=(0, 0.25), facing_deg=0)],
        analysis_config=AnalysisConfig(grid_resolution=res),
    )


def test_empty_room_fully_visible():
    room = Room25D(
        name="vacío",
        boundary=rect(0, 0, 5, 4),
        observers=[Observer(id="t", position=(2.5, 2), fov_deg=360)],
    )
    r = analyze(room)
    assert np.all(grid(r) == 1.0)
    assert r.blind_zones == [] and r.summary.unsupervised_area_m2 == 0
    assert r.summary.total_area_m2 == 20


def test_outside_boundary_is_none():
    room = Room25D(  # L: falta el cuadrado [1,2]×[1,2]
        name="L",
        boundary=[(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)],
        observers=[Observer(id="t", position=(0.25, 0.25), facing_deg=45, fov_deg=360)],
        analysis_config=AnalysisConfig(grid_resolution=0.5),
    )
    r = analyze(room)
    assert value_at(r, 1.75, 1.75) is None
    assert value_at(r, 1.75, 0.25) == 1.0 and value_at(r, 0.25, 1.75) == 1.0


def test_concave_boundary_walls_block():
    # L sin el cuadrado [1,2]×[1,2]. De E=(1.9, 0.9) a T=(0.75, 1.75) la recta cruza y=1
    # en x≈1.765: entra en el hueco (exterior) → la pared lo tapa. A (0.25, 0.25) no.
    room = Room25D(
        name="L",
        boundary=[(0, 0), (2, 0), (2, 1), (1, 1), (1, 2), (0, 2)],
        observers=[Observer(id="t", position=(1.9, 0.9), facing_deg=135, fov_deg=360)],
        analysis_config=AnalysisConfig(grid_resolution=0.5),
    )
    r = analyze(room)
    assert value_at(r, 0.75, 1.75) == 0.0  # el rayo cruza el exterior de la L
    assert value_at(r, 0.25, 0.25) == 1.0
    assert all(o.id != "boundary" for o in r.occluders_ranking)


def test_tall_box_blocks():
    r = analyze(corridor([box("caja", 1.0, 0, 1.5, 0.5, z_max=2.0)]))
    # Centros de celda: 0.25, 0.75 | caja en [1.0, 1.5] (contiene 1.25) | 1.75 ... 3.75
    assert value_at(r, 0.75, 0.25) == 1.0
    assert value_at(r, 1.25, 0.25) == 1.0  # objetivo dentro de la caja: se ignora la caja
    for x in (1.75, 2.25, 3.75):
        assert value_at(r, x, 0.25) == 0.0


def test_low_box_does_not_block():
    # El rayo baja de 1.65 a 0.75 (target_height) y nunca pasa por debajo de 0.75.
    r = analyze(corridor([box("baja", 1.0, 0, 1.5, 0.5, z_max=0.7)]))
    assert np.all(grid(r) == 1.0)


def test_floating_box_above_eye_does_not_block():
    r = analyze(corridor([box("viga", 1.0, 0, 1.5, 0.5, z_min=1.8, z_max=2.5)]))
    assert np.all(grid(r) == 1.0)


def test_medium_box_blocks_near_cells_only():
    # Caja de 1.0 m de alto en x∈[1.0, 1.5]. Rayo de E=(0, 1.65) a T=(d, 0.75):
    # z(x) = 1.65 - 0.9·x/d. La altura mínima del rayo sobre la caja es z(1.5).
    #   d=1.75: z(1.5) = 1.65 - 0.9·1.5/1.75 = 0.879 < 1.0  → bloqueado
    #   d=2.25: z(1.5) = 1.65 - 0.9·1.5/2.25 = 1.05  > 1.0  → visible
    r = analyze(corridor([box("media", 1.0, 0, 1.5, 0.5, z_max=1.0)]))
    assert value_at(r, 1.75, 0.25) == 0.0
    assert value_at(r, 2.25, 0.25) == 1.0
    assert value_at(r, 3.75, 0.25) == 1.0


def _student_shadow_room(eye: float) -> Room25D:
    """Profesor en (2.525, 0) mirando a +Y; un alumno sentado (r=0.23, h=1.25) en (2.525, 1.0)
    y mesas de la fila 2 (y∈[1.4, 1.85]) y la fila 3 (y∈[2.3, 2.75]). Las mesas miden 0.75
    de alto = target_height, así que nunca bloquean."""
    return Room25D(
        name="sombra",
        boundary=rect(0, 0, 5, 4),
        objects=[
            box("desk_fila2", 2.2, 1.4, 2.85, 1.85, z_max=0.75),
            box("desk_fila3", 2.2, 2.3, 2.85, 2.75, z_max=0.75),
        ],
        people=[Person(id="alumno_fila1", position=(2.525, 1.0))],
        observers=[Observer(id="t", position=(2.525, 0.0), eye_height=eye)],
        analysis_config=AnalysisConfig(grid_resolution=0.05),
    )


# Perfil sobre x=2.525 (pasa por el centro del alumno, r=0.23, h=1.25, en y=1.0).
# El rayo baja del ojo (H) al objetivo (0.75 a distancia d), así que sobre la huella del
# alumno su punto más BAJO es la salida y_out = 1.0 + 0.23 = 1.23. Bloquea si z(y_out) < 1.25.
# Semejanza de triángulos:  z(y_out) = H - (H-0.75)·y_out/d < 1.25
#                           ⇔ d < d* = y_out·(H-0.75)/(H-1.25)
# Mesa fila 2: y ∈ [1.4, 1.85]; mesa fila 3: y ∈ [2.3, 2.75]; celdas de 5 cm.
SHADOW_CASES = [
    # H=1.85 (profesor de pie sobre tarima de 20 cm): d* = 1.23·1.10/0.60 = 2.255
    #   → tapa toda la mesa de la fila 2, nada de la fila 3.
    (1.85, [1.275, 1.425, 1.825, 2.225], [2.275, 2.325, 2.725]),
    # H=1.65 (de pie): d* = 1.23·0.90/0.40 = 2.7675 → la sombra ya cubre la fila 3.
    (1.65, [1.425, 1.825, 2.325, 2.725], [2.775, 3.025]),
    # H=1.40 (sentado): d* = 1.23·0.65/0.15 = 5.33 → todo el fondo del salón (y < 4).
    (1.40, [1.425, 2.725, 3.975], []),
]


@pytest.mark.parametrize(("eye", "blocked", "visible"), SHADOW_CASES)
def test_seated_student_shadow(eye, blocked, visible):
    r = analyze(_student_shadow_room(eye))
    for y in blocked:
        assert value_at(r, 2.525, y) == 0.0, y
    for y in visible:
        assert value_at(r, 2.525, y) == 1.0, y
    assert value_at(r, 2.525, 0.725) == 1.0  # delante del alumno
    assert value_at(r, 2.525, 1.0) == 1.0  # dentro del propio alumno: se ignora


def test_fov_and_max_distance():
    room = Room25D(
        name="fov",
        boundary=rect(0, 0, 4, 4),
        observers=[Observer(id="t", position=(2, 2), facing_deg=90, fov_deg=90, max_distance=1.5)],
        analysis_config=AnalysisConfig(grid_resolution=0.5),
    )
    r = analyze(room)
    assert value_at(r, 2.25, 2.75) == 1.0  # delante, cerca
    assert value_at(r, 2.25, 1.25) == 0.0  # detrás
    assert value_at(r, 3.75, 2.25) == 0.0  # a 7.1° de +X: fuera del cono de ±45° en 90°
    assert value_at(r, 2.25, 3.75) == 0.0  # delante pero a 1.77 m > max_distance


def test_observer_weights_combined():
    a = Observer(id="a", position=(0.5, 0.25), facing_deg=0, fov_deg=90, time_weight=3)
    b = Observer(id="b", position=(0.5, 0.25), facing_deg=180, fov_deg=90, time_weight=1)
    room = corridor(observers=[a, b], length=1.0)
    r = analyze(room)
    assert value_at(r, 0.75, 0.25) == 0.75  # solo lo ve a: 3/(3+1)
    assert value_at(r, 0.25, 0.25) == 0.25  # solo lo ve b
    room0 = corridor(
        observers=[
            a.model_copy(update={"time_weight": 0}),
            b.model_copy(update={"time_weight": 0}),
        ],
        length=1.0,
    )
    assert np.all(grid(analyze(room0)) == 0.5)  # Σ=0 → pesos iguales


def test_observer_person_is_not_obstacle():
    teacher = Person(id="profe", role="teacher", position=(0.25, 0.25), height=1.75)
    r = analyze(
        corridor(
            people=[teacher], observers=[Observer(id="t", position=(0.25, 0.25), facing_deg=0)]
        )
    )
    assert np.all(grid(r) == 1.0) and r.occluders_ranking == []


def test_hand_built_case_student_blind_zone_ranking():
    # Pasillo 3.5×0.5 m, celdas de 0.5 m: centros x = 0.25, 0.75, ..., 3.25.
    # Columna alta en x∈[0.9, 1.1] → bloquea x ≥ 1.25 (5 celdas = 1.25 m²).
    # Mesa en x∈[2, 3] (celdas 2.25 y 2.75); silla en x∈[3.05, 3.45] con el alumno mirando a -X.
    chair = RoomObject(
        id="silla",
        type="chair",
        footprint=rect(3.05, 0.05, 3.45, 0.45),
        z_max=0.85,
        seat_slot=SeatSlot(position=(3.25, 0.25), facing_deg=180),
    )
    desk = RoomObject(id="mesa", type="student_desk", footprint=rect(2, 0, 3, 0.5), z_max=0.75)
    pillar = box("columna", 0.9, 0, 1.1, 0.5, z_max=3.0)
    student = Person(id="alumno", position=(3.25, 0.25), seat_id="silla", radius=0.2)
    r = analyze(corridor([pillar, desk, chair], [student], length=3.5))

    assert [value_at(r, x, 0.25) for x in (0.25, 0.75)] == [1.0, 1.0]
    assert [value_at(r, x + 0.25, 0.25) for x in (1, 1.5, 2, 2.5, 3)] == [0.0] * 5

    (zone,) = r.blind_zones
    assert zone.area_m2 == 1.25 and zone.holes == []
    assert Polygon(zone.exterior).equals(shp_box(1.0, 0.0, 3.5, 0.5))

    assert [(o.id, o.blind_area_m2) for o in r.occluders_ranking] == [("columna", 1.25)]

    (st,) = r.per_student
    assert (st.desk_id, st.visible_fraction, st.occluded_by) == ("mesa", 0.0, ["columna"])

    s = r.summary
    assert (s.total_area_m2, s.unsupervised_area_m2, s.students_at_risk) == (1.75, 1.25, 1)
    assert s.unsupervised_fraction == round(1.25 / 1.75, 4)


def test_shared_blame_between_two_occluders():
    # Dos columnas altas seguidas: cada celda de detrás tiene 2 bloqueadores → 1/2 cada uno.
    # Detrás de la primera y antes de la segunda (x=1.75) solo bloquea la primera.
    a = box("a", 0.9, 0, 1.1, 0.5, z_max=3)
    b = box("b", 1.9, 0, 2.1, 0.5, z_max=3)
    r = analyze(corridor([a, b], length=3.0))
    # a: 1.25, 1.75 enteras (0.5 m²) + 2.25, 2.75 a medias (0.25 m²) = 0.75; b: 0.25
    assert [(o.id, o.blind_area_m2) for o in r.occluders_ranking] == [("a", 0.75), ("b", 0.25)]
    assert sum(o.blind_area_m2 for o in r.occluders_ranking) == r.summary.unsupervised_area_m2


def test_desk_assignment_uses_front_of_seat():
    # En los samples la mesa de la fila de atrás está a 0.23 m del asiento y la propia a 0.22:
    # sin la regla de 'delante' sería ambiguo.
    room = Room25D.model_validate(json.loads((SAMPLES / "aula_estandar.json").read_text()))
    for st in analyze(room).per_student:
        assert st.desk_id == st.person_id.replace("st_", "desk_")


def test_blind_zone_with_hole():
    # Observador en el centro con alcance corto: la zona ciega es el salón con un agujero
    # (el disco visible alrededor del profesor).
    room = Room25D(
        name="agujero",
        boundary=rect(0, 0, 4, 4),
        observers=[Observer(id="t", position=(2, 2), fov_deg=360, max_distance=0.8)],
        analysis_config=AnalysisConfig(grid_resolution=0.25),
    )
    (zone,) = analyze(room).blind_zones
    assert len(zone.holes) == 1


def bench_room() -> Room25D:
    """10×8 m, 40 alumnos (8 columnas × 5 filas), dos observadores."""
    return rows_room(
        "benchmark",
        10,
        8,
        cols_x=[0.9 + i * 1.18 for i in range(8)],
        rows_y=[1.8, 2.9, 4.0, 5.1, 6.2],
        extra=[box("columna", 9.6, 4, 10, 4.4, z_max=3)],
        observers=[
            Observer(id="frente", position=(5, 0.8), time_weight=0.7),
            Observer(id="pasillo", position=(0.3, 4.5), facing_deg=0, time_weight=0.3),
        ],
    )


def test_benchmark_40_students_under_2s():
    room = bench_room()
    assert len(room.people) == 40
    analyze(room)  # calentamiento (imports perezosos de shapely/numpy)
    t0 = time.perf_counter()
    r = analyze(room)
    elapsed = time.perf_counter() - t0
    print(f"\nbenchmark 10×8 m, 40 alumnos, 2 observadores, 10 cm: {elapsed * 1000:.0f} ms")
    assert r.visibility_grid.cols == 100 and r.visibility_grid.rows == 80
    assert elapsed < 2.0


@pytest.mark.parametrize("name", ["aula_pequena", "aula_estandar", "aula_en_u", "bench"])
def test_25d_matches_3d(name):
    pytest.importorskip("open3d")
    from app.engine.raycast3d import visibility_3d

    if name == "bench":
        room = bench_room()
    else:
        room = Room25D.model_validate(json.loads((SAMPLES / f"{name}.json").read_text()))
    g2 = grid(analyze(room))
    g3 = visibility_3d(room)
    inside = ~np.isnan(g2)
    assert np.array_equal(inside, ~np.isnan(g3))
    agree = float(np.isclose(g2[inside], g3[inside], atol=1e-3).mean())
    print(f"\n{name}: concordancia 2.5D/3D = {agree:.2%}")
    assert agree >= 0.95
