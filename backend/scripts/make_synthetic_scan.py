"""Genera escaneos sintéticos de un aula en samples/scans/.

Uso (desde backend/): python -m scripts.make_synthetic_scan

- aula_sintetica.glb: malla Y-arriba (como un GLB real), rotada 23° en planta y desplazada.
- aula_sintetica.ply: nube de puntos Z-arriba, rotada 61°, con ruido gaussiano de 5 mm.
- ground_truth.json: Room25D esperado (pizarra en y=0, origen en la esquina interior).
- roomplan_example.json: el mismo salón como CapturedRoom JSON de RoomPlan (ARKit, Y arriba).
"""

import json
import math
import random
import uuid
from pathlib import Path

import numpy as np
import trimesh

from app.core.room25d import Room25D, RoomObject, SeatSlot

OUT = Path(__file__).resolve().parents[2] / "samples" / "scans"
W, D, H = 8.0, 6.0, 3.0
COLS_X = [1.2, 2.6, 4.0, 5.4, 6.8]
ROWS_Y = [1.6, 2.7, 3.8, 4.9]  # borde frontal de cada fila de mesas
CHAIR, DESK_W, DESK_D, GAP = 0.42, 0.6, 0.45, 0.08

Box = tuple[float, float, float, float, float, float]  # x0, y0, z0, x1, y1, z1


def rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    r = lambda v: round(v, 3)  # noqa: E731
    return [(r(x0), r(y0)), (r(x1), r(y0)), (r(x1), r(y1)), (r(x0), r(y1))]


def layout() -> list[tuple[RoomObject, list[Box]]]:
    """Cada objeto del ground truth con las cajas que forman su malla."""
    items: list[tuple[RoomObject, list[Box]]] = []

    def add(oid, kind, b: Box, parts=None, **kw):
        fp = rect(b[0], b[1], b[3], b[4])
        obj = RoomObject(id=oid, type=kind, footprint=fp, z_min=b[2], z_max=b[5], **kw)
        items.append((obj, parts or [b]))

    add("whiteboard", "whiteboard", (1.5, 0, 0.9, 6.5, 0.05, 2.1))
    add(
        "teacher_desk",
        "teacher_desk",
        (5.8, 0.4, 0, 7.2, 1.1, 0.76),
        table(5.8, 0.4, 7.2, 1.1, 0.76),
    )
    add("column", "column", (7.7, 3.0, 0, 8.0, 3.3, H))
    add("door", "door", (7.0, 5.95, 0, 7.9, 6.0, 2.1), blocks_vision=False)
    add("shelf", "shelf", (0, 4.6, 0, 0.4, 5.6, 1.8))
    n = 0
    for yd in ROWS_Y:
        for x in COLS_X:
            n += 1
            x0, x1 = x - DESK_W / 2, x + DESK_W / 2
            desk: Box = (x0, yd, 0, x1, yd + DESK_D, 0.75)
            add(f"desk_{n:02d}", "student_desk", desk, table(x0, yd, x1, yd + DESK_D, 0.75))
            cy = yd + DESK_D + GAP + CHAIR / 2
            c0, c1 = (x - CHAIR / 2, cy - CHAIR / 2), (x + CHAIR / 2, cy + CHAIR / 2)
            slot = SeatSlot(position=(round(x, 3), round(cy, 3)), facing_deg=270)
            box: Box = (c0[0], c0[1], 0, c1[0], c1[1], 0.88)
            add(f"chair_{n:02d}", "chair", box, chair(c0, c1), seat_slot=slot)
    return items


def table(x0: float, y0: float, x1: float, y1: float, h: float) -> list[Box]:
    t = 0.03
    legs = [(a, b, 0, a + t, b + t, h - 0.03) for a in (x0, x1 - t) for b in (y0, y1 - t)]
    return [(x0, y0, h - 0.03, x1, y1, h), *legs]


def chair(c0: tuple[float, float], c1: tuple[float, float]) -> list[Box]:
    """Asiento a 0.46 m, cuatro patas y respaldo del lado +Y (el alumno mira a -Y)."""
    (x0, y0), (x1, y1) = c0, c1
    t = 0.03
    legs = [(a, b, 0, a + t, b + t, 0.43) for a in (x0, x1 - t) for b in (y0, y1 - t)]
    return [(x0, y0, 0.43, x1, y1, 0.46), (x0, y1 - t, 0.46, x1, y1, 0.88), *legs]


def room_mesh() -> trimesh.Trimesh:
    """Solo las caras interiores de piso, techo y paredes (lo que ve un escáner) + muebles."""
    quads = [
        [(0, 0, 0), (W, 0, 0), (W, D, 0), (0, D, 0)],
        [(0, 0, H), (0, D, H), (W, D, H), (W, 0, H)],
        [(0, 0, 0), (0, 0, H), (W, 0, H), (W, 0, 0)],
        [(0, D, 0), (W, D, 0), (W, D, H), (0, D, H)],
        [(0, 0, 0), (0, D, 0), (0, D, H), (0, 0, H)],
        [(W, 0, 0), (W, 0, H), (W, D, H), (W, D, 0)],
    ]
    parts = [trimesh.Trimesh(vertices=q, faces=[[0, 1, 2], [0, 2, 3]]) for q in quads]
    for _, boxes in layout():
        for x0, y0, z0, x1, y1, z1 in boxes:
            b = trimesh.creation.box(bounds=[(x0, y0, z0), (x1, y1, z1)])
            parts.append(b)
    return trimesh.util.concatenate(parts)  # type: ignore[return-value]


def plan_transform(deg: float, dx: float, dy: float) -> np.ndarray:
    m = trimesh.transformations.rotation_matrix(math.radians(deg), [0, 0, 1])
    m[:2, 3] = dx, dy
    return m


Z_UP_TO_Y_UP = trimesh.transformations.rotation_matrix(-math.pi / 2, [1, 0, 0])


def ground_truth() -> Room25D:
    return Room25D(
        name="Aula sintética", boundary=rect(0, 0, W, D), objects=[o for o, _ in layout()]
    )


def make_glb() -> bytes:
    mesh = room_mesh()
    mesh.apply_transform(Z_UP_TO_Y_UP @ plan_transform(23, 3.1, -1.7))
    return mesh.export(file_type="glb")  # type: ignore[return-value]


def make_ply(n: int = 200_000) -> bytes:
    mesh = room_mesh()
    mesh.apply_transform(plan_transform(61, -2.0, 5.0))
    pts, _ = trimesh.sample.sample_surface(mesh, n, seed=1)
    pts = pts + np.random.default_rng(1).normal(0, 0.005, pts.shape)
    header = (
        f"ply\nformat binary_little_endian 1.0\nelement vertex {n}\n"
        "property float x\nproperty float y\nproperty float z\nend_header\n"
    )
    return header.encode() + pts.astype("<f4").tobytes()


def _mat(plan_xy: tuple[float, float], height: float, yaw_deg: float, phi: float) -> list[float]:
    """Transform ARKit (columnas, Y arriba) de un objeto del salón Z-arriba.

    El salón se rota `phi` en planta; ARKit = (x, z, -y) y el piso queda en y = -1.4 m
    (el origen de ARKit es donde arrancó el iPhone). `yaw_deg` = hacia dónde apunta +X local;
    +Z local (el frente del objeto) queda a yaw - 90°: con yaw 0 las sillas miran a -Y.
    """
    p = math.radians(phi)
    x, y = plan_xy
    px, py = x * math.cos(p) - y * math.sin(p), x * math.sin(p) + y * math.cos(p)
    a = math.radians(yaw_deg + phi)
    ax = (math.cos(a), 0.0, -math.sin(a))  # +X local en ARKit
    ay = (0.0, 1.0, 0.0)
    az = (
        ax[1] * ay[2] - ax[2] * ay[1],
        ax[2] * ay[0] - ax[0] * ay[2],
        ax[0] * ay[1] - ax[1] * ay[0],
    )
    t = (px, height - 1.4, -py)
    cols = [(*ax, 0.0), (*ay, 0.0), (*az, 0.0), (*t, 1.0)]
    return [round(v, 6) for col in cols for v in col]


def make_roomplan(phi: float = 30.0) -> dict:
    """CapturedRoom JSON (formato de Codable de RoomPlan, iOS 17) del mismo salón.

    RoomPlan no tiene pizarra ni columna: la pizarra no aparece y la columna se omite.
    """

    rng = random.Random(7)

    def ident() -> str:
        return str(uuid.UUID(int=rng.getrandbits(128))).upper()

    conf: dict = {"high": {}}

    def surface(cat, cx, cy, yaw, w, h, z0=0.0) -> dict:
        return {
            "identifier": ident(),
            "parentIdentifier": None,
            "category": cat,
            "confidence": conf,
            "dimensions": [w, h, 0.0],
            "transform": _mat((cx, cy), z0 + h / 2, yaw, phi),
            "completedEdges": [],
            "polygonCorners": [],
            "curve": None,
            "story": 0,
        }

    walls = [
        surface({"wall": {}}, W / 2, 0, 0, W, H),
        surface({"wall": {}}, W, D / 2, 90, D, H),
        surface({"wall": {}}, W / 2, D, 180, W, H),
        surface({"wall": {}}, 0, D / 2, 270, D, H),
    ]
    doors = [surface({"door": {"isOpen": False}}, 7.45, D, 180, 0.9, 2.1)]
    windows = [surface({"window": {}}, 0, 3.0, 270, 2.0, 1.2, z0=1.0)]
    objects: list[dict] = []
    for o, _ in layout():
        cat = {"student_desk": "table", "teacher_desk": "table", "chair": "chair"}.get(o.type)
        cat = "storage" if o.type == "shelf" else cat
        if cat is None:
            continue
        (x0, y0), (x1, y1) = o.footprint[0], o.footprint[2]
        objects.append(
            {
                "identifier": ident(),
                "parentIdentifier": None,
                "category": {cat: {}},
                "confidence": {"medium": {}} if cat == "storage" else conf,
                "dimensions": [round(x1 - x0, 3), o.z_max, round(y1 - y0, 3)],
                "transform": _mat(((x0 + x1) / 2, (y0 + y1) / 2), o.z_max / 2, 0.0, phi),
                "attributes": {},
                "story": 0,
            }
        )
    return {
        "identifier": ident(),
        "version": 2,
        "story": 0,
        "walls": walls,
        "doors": doors,
        "windows": windows,
        "openings": [],
        "objects": objects,
        "floors": [],
        "sections": [],
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "aula_sintetica.glb").write_bytes(make_glb())
    (OUT / "aula_sintetica.ply").write_bytes(make_ply())
    gt = ground_truth().model_dump(mode="json")
    (OUT / "ground_truth.json").write_text(json.dumps(gt, indent=2, ensure_ascii=False) + "\n")
    rp = json.dumps(make_roomplan(), indent=2)
    (OUT / "roomplan_example.json").write_text(rp + "\n")
    for f in sorted(OUT.iterdir()):
        print(f"{f.name}: {f.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
