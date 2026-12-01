"""Optimizador de supervisión: prueba variantes del salón y devuelve las que más reducen la
zona ciega.

Cribado rápido: la visibilidad de cada observador se cachea por (escena, observador), así que
mover u agregar un observador cuesta una sola pasada del motor (~10 ms en el aula estándar).
El área ciega del cribado se cuenta por celdas; las variantes finalistas se re-analizan con
`analyze()` completo para dar cifras exactas.
"""

import math
import time
from dataclasses import dataclass, field

import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from app.core.analysis import AnalysisResult
from app.core.optimization import Change, OptimizeResult, Variant
from app.core.room25d import Observer, Point2, Room25D
from app.engine import analyze
from app.engine.visibility import (
    Obstacle,
    build_obstacles,
    make_grid,
    observer_pass,
    observer_weights,
)

DEFAULT_MAX_VARIANTS = 300
CLEARANCE = 0.25  # m libres alrededor del profesor (cabe en un pasillo de 0.5 m)
CANDIDATE_STEP = 0.3
# Fracciones del tiempo probadas para un punto de recorrido nuevo. Con el umbral de 0.5 un
# 20 % casi nunca cambia el área ciega; por eso se prueban repartos más fuertes.
WALK_WEIGHTS = (0.2, 0.35, 0.5)
PLATFORM = 0.2  # m que sube el ojo con una tarima
DESK_FOLLOW = 1.0  # el observador acompaña al pupitre si está a <= 1 m de él


class Evaluator:
    """Fracción ciega aproximada (por celdas) con caché de pasadas por observador."""

    def __init__(self, room: Room25D):
        self.cfg = room.analysis_config
        self.grid = make_grid(room)
        self.area = Polygon(room.boundary).area
        self._obstacles: dict[str, list[Obstacle]] = {}
        self._passes: dict[tuple[str, str], np.ndarray] = {}
        self.count = 0

    def combined(self, room: Room25D) -> np.ndarray:
        # Asume contorno y config del salón base: solo cambian objetos, personas, observadores.
        key = room.model_dump_json(include={"objects", "people"})
        if key not in self._obstacles:
            self._obstacles[key] = build_obstacles(room)
        out = np.zeros(self.grid.xs.size)
        for obs, w in zip(room.observers, observer_weights(room.observers), strict=True):
            k = (key, obs.model_dump_json(exclude={"id", "time_weight"}))
            if k not in self._passes:
                vis = observer_pass(self.grid, self._obstacles[key], obs, self.cfg.target_height)
                self._passes[k] = vis[0]
            out += w * self._passes[k]
        self.count += 1
        return out

    def blind_fraction(self, room: Room25D) -> float:
        blind = self.grid.inside & (self.combined(room) < self.cfg.visible_threshold)
        return float(np.count_nonzero(blind)) * self.grid.res**2 / self.area if self.area else 0.0


@dataclass
class Context:
    """Datos del salón original que comparten todas las variantes."""

    room: Room25D
    main: Observer
    students_center: Point2
    boundary: Polygon
    front: tuple[float, float]  # dirección "hacia la pizarra" (eje del bbox)
    free: list[Point2] = field(default_factory=list)

    @classmethod
    def build(cls, room: Room25D) -> "Context":
        boundary = Polygon(room.boundary)
        main = max(room.observers, key=lambda o: o.time_weight)
        students = [p.position for p in room.people if p.role == "student"]
        c = boundary.centroid
        center = (
            (float(np.mean([s[0] for s in students])), float(np.mean([s[1] for s in students])))
            if students
            else (c.x, c.y)
        )
        board = [o for o in room.objects if o.type == "whiteboard"]
        ref = Polygon(board[0].footprint).centroid.coords[0] if board else main.position
        ctx = cls(room, main, center, boundary, _front_axis(boundary, ref))
        ctx.free = free_points(room, CANDIDATE_STEP, ignore_teachers_at=main.position)
        return ctx

    def where(self, p: Point2) -> str:
        """Ubicación legible: frente/centro/fondo y lado izquierdo/derecho mirando al frente."""
        minx, miny, maxx, maxy = self.boundary.bounds
        fx, fy = self.front
        cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
        depth = abs(fx) * (maxx - minx) + abs(fy) * (maxy - miny)
        width = abs(fy) * (maxx - minx) + abs(fx) * (maxy - miny)
        along = 0.5 - ((p[0] - cx) * fx + (p[1] - cy) * fy) / depth  # 0 = frente, 1 = fondo
        lateral = ((p[0] - cx) * fy - (p[1] - cy) * fx) / (width / 2)  # >0 = derecha
        zone = "frente" if along < 1 / 3 else "fondo" if along > 2 / 3 else "centro"
        side = "derecho" if lateral > 1 / 3 else "izquierdo" if lateral < -1 / 3 else ""
        if side:
            return f"{zone}, lado {side} mirando al frente"
        return "centro del aula" if zone == "centro" else f"{zone}, al centro"


def _front_axis(boundary: Polygon, ref: Point2) -> tuple[float, float]:
    minx, miny, maxx, maxy = boundary.bounds
    sides = {
        (0.0, -1.0): ref[1] - miny,
        (0.0, 1.0): maxy - ref[1],
        (-1.0, 0.0): ref[0] - minx,
        (1.0, 0.0): maxx - ref[0],
    }
    return min(sides, key=lambda k: sides[k])


def free_points(
    room: Room25D, step: float, ignore_teachers_at: Point2 | None = None
) -> list[Point2]:
    """Puntos de una grilla dentro del contorno donde cabe un profesor de pie."""
    boundary = Polygon(room.boundary)
    inner = boundary.buffer(-CLEARANCE)
    shapes = [Polygon(o.footprint) for o in room.objects]
    shapes += [
        Point(p.position).buffer(p.radius)
        for p in room.people
        if not (p.role == "teacher" and _near(p.position, ignore_teachers_at, p.radius))
    ]
    blocked = unary_union(shapes).buffer(CLEARANCE) if shapes else Polygon()
    minx, miny, maxx, maxy = boundary.bounds
    out = []
    for y in np.arange(miny + step / 2, maxy, step):
        for x in np.arange(minx + step / 2, maxx, step):
            pt = Point(x, y)
            if inner.contains(pt) and not blocked.contains(pt):
                out.append((round(float(x), 3), round(float(y), 3)))
    return out


def _near(a: Point2, b: Point2 | None, tol: float) -> bool:
    return b is not None and math.dist(a, b) <= tol


def facing_to(p: Point2, target: Point2) -> float:
    return round(math.degrees(math.atan2(target[1] - p[1], target[0] - p[0])), 1)


def _subsample(items: list, n: int) -> list:
    if n <= 0:
        return []
    if len(items) <= n:
        return items
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)] if n > 1 else items[:1]


def _fmt(p: Point2) -> str:
    return f"({p[0]:.2f}, {p[1]:.2f})"


# --- Transformaciones (cada una devuelve un Room25D nuevo) ---


def move_observer(room: Room25D, obs_id: str, p: Point2, target: Point2) -> Room25D:
    """Mueve el observador (y a la Person profesor que esté en su sitio) mirando a `target`."""
    old = next(o for o in room.observers if o.id == obs_id)
    observers = [
        o.model_copy(update={"position": p, "facing_deg": facing_to(p, target)})
        if o.id == obs_id
        else o
        for o in room.observers
    ]
    people = [
        q.model_copy(update={"position": p})
        if q.role == "teacher" and _near(q.position, old.position, q.radius)
        else q
        for q in room.people
    ]
    return room.model_copy(update={"observers": observers, "people": people})


def add_walk_point(
    room: Room25D, p: Point2, target: Point2, template: Observer, weight: float = 0.2
) -> Room25D:
    """Agrega un observador con `weight` del tiempo; el resto se reescala proporcionalmente."""
    total = sum(o.time_weight for o in room.observers) or 1.0
    scaled = [
        o.model_copy(update={"time_weight": round(o.time_weight * (1 - weight), 4)})
        for o in room.observers
    ]
    taken = {o.id for o in room.observers} | {o.id for o in room.objects}
    taken |= {q.id for q in room.people}
    oid, n = "walk_point", 1
    while oid in taken:
        n += 1
        oid = f"walk_point_{n}"
    new = template.model_copy(
        update={
            "id": oid,
            "position": p,
            "facing_deg": facing_to(p, target),
            "time_weight": round(total * weight, 4),
        }
    )
    return room.model_copy(update={"observers": [*scaled, new]})


def raise_observer(room: Room25D, obs_id: str) -> Room25D:
    observers = [
        o.model_copy(update={"eye_height": round(o.eye_height + PLATFORM, 3)})
        if o.id == obs_id
        else o
        for o in room.observers
    ]
    return room.model_copy(update={"observers": observers})


@dataclass
class Candidate:
    description: str
    changes: list[Change]
    room: Room25D
    score: float = 1.0  # fracción ciega del cribado
    point: Point2 | None = None


def _screen(ev: Evaluator, cands: list[Candidate]) -> Candidate | None:
    for c in cands:
        c.score = ev.blind_fraction(c.room)
    return min(cands, key=lambda c: c.score, default=None)


def best_move(ctx: Context, ev: Evaluator, n: int) -> Candidate | None:
    m = ctx.main
    cands = []
    for p in _subsample(ctx.free, n):
        if math.dist(p, m.position) < 1e-6:
            continue
        desc = f"Mover a '{m.id}' a {_fmt(p)} ({ctx.where(p)}), mirando a los alumnos"
        ch = Change(kind="move_observer", target_id=m.id, description=desc)
        room = move_observer(ctx.room, m.id, p, ctx.students_center)
        cands.append(Candidate(desc, [ch], room, point=p))
    return _screen(ev, cands)


def best_walk(
    ctx: Context, ev: Evaluator, n: int, base: Room25D, target: Point2, near: Point2 | None = None
) -> Candidate | None:
    """Mejor punto de recorrido nuevo sobre `base`. Con `near`, solo los n puntos más cercanos."""
    pts = ctx.free
    if near is not None:
        pts = sorted(pts, key=lambda p: math.dist(p, near))[:n]
    cands = []
    for p in _subsample(pts, n):
        look = target if math.dist(p, target) > 0.5 else ctx.students_center
        for w in WALK_WEIGHTS:  # la pasada se cachea: probar otro peso no vuelve a trazar rayos
            room = add_walk_point(base, p, look, ctx.main, w)
            new = room.observers[-1]
            desc = (
                f"Agregar un punto de recorrido '{new.id}' en {_fmt(p)} ({ctx.where(p)}) "
                f"con el {w:.0%} del tiempo"
            )
            ch = Change(kind="add_observer", target_id=new.id, description=desc)
            cands.append(Candidate(desc, [ch], room, point=p))
    return _screen(ev, cands)


def _desk_candidates(ctx: Context, n: int) -> list[Candidate]:
    room = ctx.room
    desk = next((o for o in room.objects if o.type == "teacher_desk"), None)
    if desk is None:
        return []
    poly = Polygon(desk.footprint)
    others = [Polygon(o.footprint) for o in room.objects if o.id != desk.id]
    others += [Point(p.position).buffer(p.radius) for p in room.people if p.role == "student"]
    blocked = unary_union(others).buffer(0.3) if others else Polygon()
    inner = ctx.boundary.buffer(-0.02)
    m = ctx.main
    follow = poly.distance(Point(m.position)) <= DESK_FOLLOW
    fixed = [Point(o.position) for o in room.observers if not (follow and o.id == m.id)]
    c = poly.centroid
    cands = []
    for p in free_points(room.model_copy(update={"objects": [], "people": []}), 0.5):
        dx, dy = p[0] - c.x, p[1] - c.y
        if math.hypot(dx, dy) < 0.25:
            continue
        moved = affinity.translate(poly, dx, dy)
        if not inner.contains(moved) or moved.intersects(blocked):
            continue
        if any(moved.buffer(CLEARANCE).contains(f) for f in fixed):
            continue
        fp = [(round(x + dx, 3), round(y + dy, 3)) for x, y in desk.footprint]
        objects = [
            o.model_copy(update={"footprint": fp}) if o.id == desk.id else o for o in room.objects
        ]
        variant = room.model_copy(update={"objects": objects})
        desc = f"Mover el pupitre '{desk.id}' a {_fmt(p)} ({ctx.where(p)})"
        changes = [Change(kind="move_teacher_desk", target_id=desk.id, description=desc)]
        if follow:
            op = (round(m.position[0] + dx, 3), round(m.position[1] + dy, 3))
            spot = Point(op)
            if not ctx.boundary.buffer(-CLEARANCE).contains(spot) or blocked.contains(spot):
                continue
            if moved.contains(spot):
                continue
            variant = move_observer(variant, m.id, op, ctx.students_center)
            d2 = f"El profesor '{m.id}' lo acompaña: se coloca en {_fmt(op)}"
            changes.append(Change(kind="move_observer", target_id=m.id, description=d2))
            desc += " con el profesor junto a él"
        cands.append(Candidate(desc, changes, variant, point=p))
    return _subsample(cands, n)


def _with_platform(c: Candidate, obs_id: str) -> Candidate:
    desc = f"Tarima de {PLATFORM * 100:.0f} cm para '{obs_id}' (ojos +{PLATFORM:.1f} m)"
    ch = Change(kind="raise_platform", target_id=obs_id, description=desc)
    full = f"{c.description} + tarima" if c.changes else desc
    return Candidate(full, [*c.changes, ch], raise_observer(c.room, obs_id))


def blind_centroid(ev: Evaluator, room: Room25D) -> Point2 | None:
    g = ev.grid
    blind = g.inside & (ev.combined(room) < ev.cfg.visible_threshold)
    if not blind.any():
        return None
    return (float(g.xs[blind].mean()), float(g.ys[blind].mean()))


def explain(base: AnalysisResult, new: AnalysisResult) -> str:
    b, a = base.summary, new.summary
    parts = [
        f"La zona ciega pasa de {b.unsupervised_fraction:.1%} ({b.unsupervised_area_m2:.2f} m²) "
        f"a {a.unsupervised_fraction:.1%} ({a.unsupervised_area_m2:.2f} m²), "
        f"{a.unsupervised_area_m2 - b.unsupervised_area_m2:+.2f} m².",
        f"Alumnos en riesgo: {b.students_at_risk} → {a.students_at_risk}.",
    ]
    after = {o.id: o.blind_area_m2 for o in new.occluders_ranking}
    gone = [
        f"{o.id} tapaba {o.blind_area_m2:.2f} m², ahora {after.get(o.id, 0.0):.2f} m²"
        for o in base.occluders_ranking[:3]
        if after.get(o.id, 0.0) < o.blind_area_m2 - 0.01
    ]
    if gone:
        parts.append("Principales oclusores: " + "; ".join(gone) + ".")
    return " ".join(parts)


def optimize(
    room: Room25D, max_variants: int = DEFAULT_MAX_VARIANTS, top: int = 3
) -> OptimizeResult:
    """Prueba hasta ~max_variants variantes y devuelve las `top` mejores que reducen la zona
    ciega (la mejor de cada tipo, para que sean alternativas distintas)."""
    t0 = time.perf_counter()
    base = analyze(room)
    if not room.observers:
        return OptimizeResult(baseline=base.summary, variants=[], evaluated=0, compute_ms=0.0)
    ctx = Context.build(room)
    ev = Evaluator(room)
    target = blind_centroid(ev, room) or ctx.students_center
    n = max(3, max_variants)
    move = best_move(ctx, ev, n * 2 // 5)
    walk = best_walk(ctx, ev, n * 2 // 5, room, target)
    desk = _screen(ev, _desk_candidates(ctx, n // 5))
    finalists = [c for c in (move, walk, desk) if c]
    original = Candidate("", [], room)
    finalists += [_with_platform(c, ctx.main.id) for c in (original, move) if c]
    if move:  # recorrido complementario: se busca sobre el salón ya con el profesor movido
        extra = best_walk(ctx, ev, n * 2 // 5, move.room, blind_centroid(ev, move.room) or target)
        if extra:
            d = extra.description
            extra.description = f"{move.description} + {d[0].lower()}{d[1:]}"
            extra.changes = [*move.changes, *extra.changes]
            finalists.append(extra)

    variants = []
    for c in finalists:
        res = analyze(c.room)
        s = res.summary
        if s.unsupervised_area_m2 >= base.summary.unsupervised_area_m2:
            continue
        variants.append(
            Variant(
                description=c.description,
                changes=c.changes,
                room=c.room,
                summary=s,
                delta_unsupervised_m2=round(
                    s.unsupervised_area_m2 - base.summary.unsupervised_area_m2, 4
                ),
                delta_unsupervised_fraction=round(
                    s.unsupervised_fraction - base.summary.unsupervised_fraction, 4
                ),
                delta_students_at_risk=s.students_at_risk - base.summary.students_at_risk,
                explanation=explain(base, res),
            )
        )
    variants.sort(key=lambda v: (v.summary.unsupervised_fraction, len(v.changes)))
    return OptimizeResult(
        baseline=base.summary,
        variants=variants[:top],
        evaluated=ev.count + len(finalists),
        compute_ms=round((time.perf_counter() - t0) * 1000, 2),
    )
