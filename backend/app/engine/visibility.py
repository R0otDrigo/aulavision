"""Núcleo 2.5D: grilla, obstáculos y prueba rayo-obstáculo vectorizada con NumPy.

Un rayo va del ojo E=(ox, oy, eye_height) al objetivo T=(cx, cy, target_height).
Su proyección en planta es el segmento E→T; su altura varía linealmente con el parámetro t.
Para cada obstáculo se calcula [t_in, t_out] (Cyrus–Beck para prismas convexos, ecuación
cuadrática para cilindros) y se comprueba si [z(t_in), z(t_out)] se solapa con [z_min, z_max].
"""

import math
from dataclasses import dataclass

import numpy as np
import shapely
from shapely.geometry import Point, Polygon

from app.core.room25d import Observer, Room25D

EPS = 1e-9
WALL_ID = "boundary"  # obstáculo sintético: exterior de un contorno no convexo
WALL_Z = (-1.0, 100.0)


@dataclass
class Grid:
    origin: tuple[float, float]
    res: float
    rows: int
    cols: int
    xs: np.ndarray  # centros de celda, aplanados fila a fila (row 0 = y más baja)
    ys: np.ndarray
    inside: np.ndarray  # bool, celda dentro del contorno


@dataclass
class Obstacle:
    id: str
    kind: str  # "object" | "person" | "wall"
    z_min: float
    z_max: float
    shape: Polygon  # huella 2D (para cilindros, polígono aproximado; solo para 3D y bbox)
    pieces: list[np.ndarray]  # polígonos convexos CCW (k×2); vacío si es cilindro
    center: tuple[float, float] | None = None
    radius: float = 0.0

    def covers_xy(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        """Celdas cuyo centro cae en la huella (borde incluido)."""
        if self.center is not None:
            return (x - self.center[0]) ** 2 + (y - self.center[1]) ** 2 <= self.radius**2 + EPS
        return np.asarray(shapely.intersects_xy(self.shape, x, y))


def make_grid(room: Room25D) -> Grid:
    res = room.analysis_config.grid_resolution
    poly = Polygon(room.boundary)
    minx, miny, maxx, maxy = poly.bounds
    cols = max(1, math.ceil((maxx - minx) / res - 1e-9))
    rows = max(1, math.ceil((maxy - miny) / res - 1e-9))
    gx, gy = np.meshgrid(minx + res * (np.arange(cols) + 0.5), miny + res * (np.arange(rows) + 0.5))
    xs, ys = gx.ravel(), gy.ravel()
    inside = np.asarray(shapely.intersects_xy(poly, xs, ys))
    return Grid((minx, miny), res, rows, cols, xs, ys, inside)


def _ccw(coords: np.ndarray) -> np.ndarray:
    x, y = coords[:, 0], coords[:, 1]
    area2 = np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)
    return coords if area2 > 0 else coords[::-1]


def _convex_pieces(poly: Polygon) -> list[np.ndarray]:
    """Huella convexa → ella misma; no convexa → triangulación de Delaunay restringida."""
    if poly.convex_hull.area - poly.area <= 1e-9 * max(poly.area, 1.0):
        polys = [poly]
    else:
        polys = list(shapely.constrained_delaunay_triangles(poly).geoms)
    return [_ccw(np.asarray(p.exterior.coords)[:-1]) for p in polys]


def build_obstacles(room: Room25D) -> list[Obstacle]:
    obs: list[Obstacle] = []
    for o in room.objects:
        if o.blocks_vision:
            poly = Polygon(o.footprint)
            obs.append(Obstacle(o.id, "object", o.z_min, o.z_max, poly, _convex_pieces(poly)))
    for p in room.people:
        circle = Point(p.position).buffer(p.radius, quad_segs=8)  # 32 lados
        obs.append(Obstacle(p.id, "person", 0.0, p.height, circle, [], p.position, p.radius))
    boundary = Polygon(room.boundary)
    outside = boundary.convex_hull.difference(boundary)
    for part in getattr(outside, "geoms", [outside]):
        if not part.is_empty and part.area > EPS and isinstance(part, Polygon):
            obs.append(Obstacle(WALL_ID, "wall", *WALL_Z, part, _convex_pieces(part)))
    return obs


def observer_weights(observers: list[Observer]) -> list[float]:
    total = sum(o.time_weight for o in observers)
    if total <= 0:
        return [1.0 / len(observers)] * len(observers) if observers else []
    return [o.time_weight / total for o in observers]


def in_view(obs: Observer, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """FOV horizontal (|ángulo - facing| <= fov/2) y distancia horizontal <= max_distance."""
    dx, dy = xs - obs.position[0], ys - obs.position[1]
    dist = np.hypot(dx, dy)
    ok = dist <= obs.max_distance + EPS
    if obs.fov_deg < 360:
        ang = np.degrees(np.arctan2(dy, dx))
        diff = np.abs((ang - obs.facing_deg + 180.0) % 360.0 - 180.0)
        ok &= (diff <= obs.fov_deg / 2 + 1e-7) | (dist < EPS)
    return ok


def _clip_convex(
    poly: np.ndarray, ex: float, ey: float, tx: np.ndarray, ty: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cyrus–Beck vectorizado. Devuelve (t_in, t_out, hit) del segmento E→T con el polígono."""
    p, q = poly, np.roll(poly, -1, axis=0)
    nx, ny = q[:, 1] - p[:, 1], p[:, 0] - q[:, 0]  # normal exterior (polígono CCW)
    num = nx * (p[:, 0] - ex) + ny * (p[:, 1] - ey)  # (m,): E es fijo por observador
    den = (tx - ex)[:, None] * nx + (ty - ey)[:, None] * ny  # (N, m)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = num / den
    t_in = np.max(np.where(den < -EPS, ratio, 0.0), axis=1, initial=0.0)
    t_out = np.min(np.where(den > EPS, ratio, 1.0), axis=1, initial=1.0)
    parallel_out = np.any((np.abs(den) <= EPS) & (num < 0), axis=1)
    return t_in, t_out, (t_in < t_out - EPS) & ~parallel_out


def _clip_circle(
    c: tuple[float, float], r: float, ex: float, ey: float, tx: np.ndarray, ty: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    dx, dy = tx - ex, ty - ey
    fx, fy = ex - c[0], ey - c[1]
    a = dx * dx + dy * dy
    b = 2 * (fx * dx + fy * dy)
    cc = fx * fx + fy * fy - r * r
    disc = b * b - 4 * a * cc
    ok = (disc > 0) & (a > EPS)
    sq = np.sqrt(np.where(ok, disc, 0.0))
    a2 = np.where(ok, 2 * a, 1.0)
    t_in = np.maximum((-b - sq) / a2, 0.0)
    t_out = np.minimum((-b + sq) / a2, 1.0)
    return t_in, t_out, ok & (t_in < t_out - EPS)


def blocked_by(
    o: Obstacle, ex: float, ey: float, ez: float, tx: np.ndarray, ty: np.ndarray, tz: float
) -> np.ndarray:
    """Rayos E→T bloqueados por o (sin aplicar la regla de 'objetivo dentro de la huella')."""
    if o.center is not None:
        parts = [_clip_circle(o.center, o.radius, ex, ey, tx, ty)]
    else:
        parts = [_clip_convex(p, ex, ey, tx, ty) for p in o.pieces]
    out = np.zeros(tx.shape, bool)
    for t_in, t_out, hit in parts:
        z_in, z_out = ez + t_in * (tz - ez), ez + t_out * (tz - ez)
        lo, hi = np.minimum(z_in, z_out), np.maximum(z_in, z_out)
        out |= hit & (lo < o.z_max - EPS) & (hi > o.z_min + EPS)
    return out


def skip_for_observer(o: Obstacle, obs: Observer, target_h: float) -> bool:
    """Obstáculos que nunca bloquean a este observador: fuera del rango de alturas del rayo
    o cuya huella contiene al propio observador (p. ej. la persona-profesor)."""
    lo, hi = min(obs.eye_height, target_h), max(obs.eye_height, target_h)
    if o.z_max <= lo + EPS or o.z_min >= hi - EPS:
        return True
    ex, ey = obs.position
    return bool(o.covers_xy(np.array([ex]), np.array([ey]))[0])


def observer_pass(
    grid: Grid, obstacles: list[Obstacle], obs: Observer, target_h: float
) -> tuple[np.ndarray, np.ndarray, list[tuple[int, np.ndarray]]]:
    """Visibilidad de un observador. Devuelve (visible, n_bloqueadores, [(obstáculo, celdas)])
    con arrays aplanados del tamaño de la grilla."""
    n = grid.xs.size
    idx = np.flatnonzero(grid.inside & in_view(obs, grid.xs, grid.ys))
    tx, ty = grid.xs[idx], grid.ys[idx]
    ex, ey = obs.position
    ez = obs.eye_height
    # Prefiltro global: caja de E ∪ objetivos; por obstáculo, caja del segmento vs. caja de huella.
    region = (
        (min(ex, tx.min()), min(ey, ty.min()), max(ex, tx.max()), max(ey, ty.max()))
        if idx.size
        else None
    )
    seg_x0, seg_x1 = np.minimum(ex, tx), np.maximum(ex, tx)
    seg_y0, seg_y1 = np.minimum(ey, ty), np.maximum(ey, ty)
    nblock = np.zeros(n, np.int32)
    blockers: list[tuple[int, np.ndarray]] = []
    for k, o in enumerate(obstacles):
        if region is None or skip_for_observer(o, obs, target_h):
            continue
        bx0, by0, bx1, by1 = o.shape.bounds
        if bx0 > region[2] or bx1 < region[0] or by0 > region[3] or by1 < region[1]:
            continue
        sel = np.flatnonzero((seg_x0 <= bx1) & (seg_x1 >= bx0) & (seg_y0 <= by1) & (seg_y1 >= by0))
        if not sel.size:
            continue
        b = blocked_by(o, ex, ey, ez, tx[sel], ty[sel], target_h)
        b &= ~o.covers_xy(tx[sel], ty[sel])  # se ignora el obstáculo que contiene al objetivo
        cells = idx[sel[b]]
        if cells.size:
            nblock[cells] += 1
            blockers.append((k, cells))
    visible = np.zeros(n, bool)
    visible[idx] = nblock[idx] == 0
    return visible, nblock, blockers
