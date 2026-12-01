"""Importador de RoomPlan (Apple): CapturedRoom serializado con JSONEncoder → Room25D.

Formato: `walls`, `doors`, `windows`, `openings`, `objects`; cada elemento trae `category`
(enum Swift → `{"table": {}}` o texto), `dimensions` [x, y, z] en su marco local y `transform`
4x4 column-major (16 floats) en coordenadas ARKit (Y arriba, -Z adelante).
Planta: (x, y) = (X_arkit, -Z_arkit); altura = Y_arkit - piso.
"""

import json
import math
from typing import Any

import numpy as np
from shapely.geometry import MultiPoint, Polygon

from app.core.room25d import ObjectType, Room25D, RoomObject, SeatSlot

MAX_ITEMS = 5000
WALL_THICKNESS = 0.10  # RoomPlan da paredes sin grosor; se engrosan hacia el interior
CONFIDENCE = {"high": 0.9, "medium": 0.6, "low": 0.3}
OBJECT_TYPES: dict[str, ObjectType] = {
    "table": "student_desk",
    "chair": "chair",
    "storage": "shelf",
}
SURFACE_TYPES: dict[str, ObjectType] = {
    "walls": "wall",
    "doors": "door",
    "windows": "window",
    "openings": "door",  # vano sin puerta: no hay tipo propio, cuenta como paso
}


class _Item:
    def __init__(self, raw: Any, where: str) -> None:
        if not isinstance(raw, dict):
            raise ValueError(f"{where}: se esperaba un objeto")
        try:
            cat = raw["category"]
            self.category = str(next(iter(cat)) if isinstance(cat, dict) else cat)
            self.dims = np.asarray(raw["dimensions"], dtype=float).reshape(3)
            self.m = np.asarray(raw["transform"], dtype=float).reshape(4, 4).T  # column-major
        except (KeyError, TypeError, ValueError, StopIteration) as exc:
            raise ValueError(f"{where}: category/dimensions/transform inválidos") from exc
        if not (np.isfinite(self.dims).all() and np.isfinite(self.m).all()):
            raise ValueError(f"{where}: valores no finitos")
        if (self.dims < 0).any() or (self.dims > 100).any():
            raise ValueError(f"{where}: dimensiones fuera de rango (0..100 m)")
        conf = raw.get("confidence")
        key = next(iter(conf)) if isinstance(conf, dict) and conf else conf
        self.confidence = CONFIDENCE.get(str(key), 0.6)

    def plan(self, local_x: float, local_z: float) -> np.ndarray:
        """Punto local (x, 0, z) → planta (x, y) sin alinear."""
        p = self.m @ np.array([local_x, 0.0, local_z, 1.0])
        return np.array([p[0], -p[2]])

    def heights(self) -> tuple[float, float]:
        cy, h = self.m[1, 3], max(self.dims[1], 0.01)
        return float(cy - h / 2), float(cy + h / 2)


def _items(doc: dict, key: str) -> list[_Item]:
    raw = doc.get(key) or []
    if not isinstance(raw, list):
        raise ValueError(f"'{key}' debe ser una lista")
    return [_Item(r, f"{key}[{i}]") for i, r in enumerate(raw)]


def import_roomplan_json(name: str, data: bytes) -> Room25D:
    try:
        doc = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("El archivo .json no es JSON válido") from exc
    if not isinstance(doc, dict) or not isinstance(doc.get("walls"), list):
        raise ValueError("No parece un CapturedRoom de RoomPlan (falta la lista 'walls')")
    groups = {k: _items(doc, k) for k in [*SURFACE_TYPES, "objects"]}
    if sum(len(v) for v in groups.values()) > MAX_ITEMS:
        raise ValueError(f"Demasiados elementos (máximo {MAX_ITEMS})")
    walls = groups["walls"]
    if not walls:
        raise ValueError("El RoomPlan no tiene paredes: no se puede determinar el contorno")

    # Alineación: media circular (módulo 90°) de la dirección de las paredes, ponderada por largo.
    dirs = np.array([w.plan(1, 0) - w.plan(0, 0) for w in walls])
    th = np.arctan2(dirs[:, 1], dirs[:, 0])
    wt = np.array([w.dims[0] for w in walls])
    ang = math.atan2((wt * np.sin(4 * th)).sum(), (wt * np.cos(4 * th)).sum()) / 4
    rot = np.array([[math.cos(-ang), -math.sin(-ang)], [math.sin(-ang), math.cos(-ang)]])

    ends = np.array([w.plan(s * w.dims[0] / 2, 0) for w in walls for s in (-1, 1)]) @ rot.T
    # shortcut: contorno = envolvente convexa de las paredes; salones en L quedan rellenos.
    hull = MultiPoint([tuple(p) for p in ends]).convex_hull
    if not isinstance(hull, Polygon) or hull.area < 1.0:
        raise ValueError("Las paredes no encierran un área válida")
    off = ends.min(axis=0)
    centroid = np.asarray(hull.centroid.coords[0]) - off
    floor = min(w.heights()[0] for w in walls)

    def to_room(pts: list[np.ndarray]) -> list[tuple[float, float]]:
        out = np.asarray(pts) @ rot.T - off
        return [(round(float(x), 3), round(float(y), 3)) for x, y in out]

    objects: list[RoomObject] = []
    counts: dict[str, int] = {}

    def add(kind: ObjectType, item: _Item, fp: list[tuple[float, float]], **kw: Any) -> None:
        z0, z1 = (h - floor for h in item.heights())
        counts[kind] = counts.get(kind, 0) + 1
        objects.append(
            RoomObject(
                id=f"{kind}_{counts[kind]:02d}",
                type=kind,
                footprint=fp,
                z_min=round(max(z0, 0.0), 3),
                z_max=round(max(z1, max(z0, 0.0) + 0.01), 3),
                blocks_vision=kind not in ("door", "window"),
                confidence=item.confidence,
                **kw,
            )
        )

    for key, kind in SURFACE_TYPES.items():
        for it in groups[key]:
            a, b = to_room([it.plan(-it.dims[0] / 2, 0), it.plan(it.dims[0] / 2, 0)])
            u = np.subtract(b, a)
            if np.linalg.norm(u) < 0.05:
                continue
            n = np.array([-u[1], u[0]]) / np.linalg.norm(u)
            if np.dot(n, centroid - np.asarray(a)) < 0:
                n = -n
            t = n * max(it.dims[2], WALL_THICKNESS)
            fp = [a, b, tuple(np.add(b, t)), tuple(np.add(a, t))]
            add(kind, it, [(round(float(x), 3), round(float(y), 3)) for x, y in fp])

    for it in groups["objects"]:
        dx, dz = max(it.dims[0], 0.02) / 2, max(it.dims[2], 0.02) / 2
        fp = to_room([it.plan(sx * dx, sz * dz) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        kind = OBJECT_TYPES.get(it.category, "other")
        if kind == "student_desk" and (2 * max(dx, dz) >= 1.0 or 4 * dx * dz >= 0.8):
            kind = "teacher_desk"
        seat = None
        if kind == "chair":
            (cx, cy), (fx, fy) = (
                to_room([it.plan(0, 0)])[0],
                (it.plan(0, 1) - it.plan(0, 0)) @ rot.T,
            )
            # Supuesto: +Z local es el frente de la silla (hacia donde mira quien se sienta).
            facing = round(math.degrees(math.atan2(fy, fx)) % 360, 1)
            seat = SeatSlot(position=(cx, cy), facing_deg=facing)
        add(kind, it, fp, seat_slot=seat)

    corners = np.asarray(hull.simplify(0.02).exterior.coords)[:-1] - off
    boundary = [(round(float(x), 3) + 0.0, round(float(y), 3) + 0.0) for x, y in corners]
    return Room25D(name=name, boundary=boundary, objects=objects)
