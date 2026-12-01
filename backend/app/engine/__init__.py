"""Motor de visibilidad. API pública: analyze(room) -> AnalysisResult.

Detalles del algoritmo en docs/ALGORITMO_VISIBILIDAD.md.
"""

import time

import numpy as np
import shapely
from shapely.geometry import MultiPolygon, Point, Polygon, box

from app.core.analysis import (
    AnalysisResult,
    BlindZone,
    Occluder,
    StudentVisibility,
    Summary,
    VisibilityGrid,
)
from app.core.room25d import Person, Room25D, RoomObject
from app.engine.visibility import (
    Grid,
    build_obstacles,
    make_grid,
    observer_pass,
    observer_weights,
)

MAX_DESK_DIST = 1.0  # m entre el asiento y el borde de su mesa
RISK_FRACTION = 0.5


def analyze(room: Room25D) -> AnalysisResult:
    t0 = time.perf_counter()
    cfg = room.analysis_config
    grid = make_grid(room)
    obstacles = build_obstacles(room)
    n = grid.xs.size

    combined = np.zeros(n)
    # blame[k, celda]: visibilidad perdida (ponderada) atribuida al obstáculo k; si k
    # obstáculos tapan el mismo rayo, cada uno carga 1/k.
    blame = np.zeros((len(obstacles), n))
    for obs, w in zip(room.observers, observer_weights(room.observers), strict=True):
        visible, nblock, blockers = observer_pass(grid, obstacles, obs, cfg.target_height)
        combined += w * visible
        for k, cells in blockers:
            blame[k, cells] += w / nblock[cells]

    cell_area = grid.res**2
    boundary = Polygon(room.boundary)
    blind = _blind_union(grid, combined < cfg.visible_threshold, boundary)
    names = [(o.id, o.kind) for o in obstacles]
    real = np.array([kind != "wall" for _, kind in names], bool)

    ranking = [
        Occluder(id=names[k][0], kind=names[k][1], blind_area_m2=round(float(a) * cell_area, 4))
        for k, a in enumerate(blame.sum(axis=1))
        if real[k] and a > 0
    ]
    ranking.sort(key=lambda o: -o.blind_area_m2)

    per_student = [
        _student(p, room, grid, combined, blame, real, names, cfg.visible_threshold)
        for p in room.people
        if p.role == "student"
    ]

    values = np.where(grid.inside, np.round(combined, 4), np.nan).reshape(grid.rows, grid.cols)
    total = boundary.area
    return AnalysisResult(
        visibility_grid=VisibilityGrid(
            origin=grid.origin,
            resolution=grid.res,
            cols=grid.cols,
            rows=grid.rows,
            values=[[None if np.isnan(v) else float(v) for v in row] for row in values],
        ),
        blind_zones=[
            BlindZone(
                exterior=_coords(p.exterior),
                holes=[_coords(h) for h in p.interiors],
                area_m2=round(p.area, 4),
            )
            for p in blind
        ],
        per_student=per_student,
        occluders_ranking=ranking,
        summary=Summary(
            total_area_m2=round(total, 4),
            unsupervised_area_m2=round(sum(p.area for p in blind), 4),
            unsupervised_fraction=round(sum(p.area for p in blind) / total, 4) if total else 0.0,
            students_at_risk=sum(s.visible_fraction < RISK_FRACTION for s in per_student),
            compute_ms=round((time.perf_counter() - t0) * 1000, 2),
        ),
    )


def _coords(ring) -> list[tuple[float, float]]:  # type: ignore[no-untyped-def]
    return [(round(x, 4), round(y, 4)) for x, y in ring.coords]


def _blind_union(grid: Grid, mask: np.ndarray, boundary: Polygon) -> list[Polygon]:
    """Une las celdas ciegas (dentro del contorno) en polígonos con agujeros.
    Primero se agrupan en tramos horizontales para que la unión de shapely sea barata."""
    m = (mask & grid.inside).reshape(grid.rows, grid.cols)
    ox, oy, r = grid.origin[0], grid.origin[1], grid.res
    rects = []
    for row in range(grid.rows):
        line = np.concatenate(([0], m[row].astype(np.int8), [0]))
        starts = np.flatnonzero(np.diff(line) == 1)
        ends = np.flatnonzero(np.diff(line) == -1)
        y0 = oy + row * r
        rects += [
            box(ox + s * r, y0, ox + e * r, y0 + r) for s, e in zip(starts, ends, strict=True)
        ]
    if not rects:
        return []
    union = shapely.union_all(rects).intersection(boundary)
    geoms = union.geoms if isinstance(union, MultiPolygon) else [union]
    return [g for g in geoms if isinstance(g, Polygon) and g.area > 1e-9]


def find_desk(person: Person, room: Room25D) -> RoomObject | None:
    """Mesa del alumno: la student_desk más cercana (distancia asiento→huella <= 1 m) cuyo
    centroide está delante del asiento según seat_slot.facing_deg. Sin seat_slot no hay
    'delante' y se usa la más cercana."""
    objs = {o.id: o for o in room.objects}
    pos, facing = person.position, None
    chair = objs.get(person.seat_id) if person.seat_id else None
    if chair is not None and chair.seat_slot is not None:
        pos, facing = chair.seat_slot.position, chair.seat_slot.facing_deg
    seat = Point(pos)
    best, best_d = None, MAX_DESK_DIST
    for o in room.objects:
        if o.type != "student_desk":
            continue
        poly = Polygon(o.footprint)
        d = poly.distance(seat)
        if facing is not None:
            c = poly.centroid
            ahead = (c.x - pos[0]) * np.cos(np.radians(facing)) + (c.y - pos[1]) * np.sin(
                np.radians(facing)
            )
            if ahead <= 0:
                continue
        if d <= best_d:
            best, best_d = o, d
    return best


def _student(
    p: Person,
    room: Room25D,
    grid: Grid,
    combined: np.ndarray,
    blame: np.ndarray,
    real: np.ndarray,
    names: list[tuple[str, str]],
    threshold: float,
) -> StudentVisibility:
    desk = find_desk(p, room)
    # Sin mesa, se evalúa el círculo que ocupa el alumno.
    area = Polygon(desk.footprint) if desk else Point(p.position).buffer(p.radius)
    cells = np.flatnonzero(grid.inside & np.asarray(shapely.intersects_xy(area, grid.xs, grid.ys)))
    if not cells.size:  # mesa más pequeña que una celda: la celda más cercana a su centroide
        c = area.centroid
        d = np.where(grid.inside, (grid.xs - c.x) ** 2 + (grid.ys - c.y) ** 2, np.inf)
        cells = np.array([int(np.argmin(d))])
    score = blame[:, cells].sum(axis=1)
    order = [k for k in np.argsort(-score, kind="stable") if score[k] > 0 and real[k]]
    return StudentVisibility(
        person_id=p.id,
        desk_id=desk.id if desk else None,
        visible_fraction=round(float(np.mean(combined[cells] >= threshold)), 4),
        occluded_by=list(dict.fromkeys(names[k][0] for k in order)),
    )
