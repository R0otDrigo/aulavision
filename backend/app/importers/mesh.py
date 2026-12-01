"""Importador genérico de mallas y nubes de puntos (GLB, glTF, OBJ, PLY) → Room25D.

Pipeline: muestreo de puntos → eje vertical → piso por RANSAC (Z=0) → paredes alineadas a X/Y →
contorno rectangular → quitar piso/techo/paredes → DBSCAN → huella por cluster → clasificación
heurística por dimensiones → pizarra en la pared y=0 (convención de los samples).
"""

import io
import json
import math
from dataclasses import dataclass

import numpy as np
import trimesh
from shapely import minimum_rotated_rectangle
from shapely.geometry import MultiPoint, Polygon

from app.core.room25d import ObjectType, Room25D, RoomObject, SeatSlot

MAX_VERTICES = 5_000_000
MAX_FACES = 10_000_000
MAX_INSTANCES = 100_000
SAMPLE_POINTS = 600_000  # puntos muestreados sobre la superficie de una malla
MAX_CLOUD_POINTS = 2_000_000  # una nube más grande se submuestrea al azar
VOXEL = 0.02
FLOOR_BAND = 0.03  # lo que esté a menos de esto del piso/techo/pared se considera superficie
WALL_BAND = 0.03
DBSCAN_EPS = 0.05
MIN_CLUSTER_POINTS = 30
NEAR_WALL = 0.10

Rule = tuple[tuple[float, float], tuple[float, float], tuple[float, float], tuple[float, float]]


def _rules(h: float) -> dict[ObjectType, Rule]:
    """Rangos (largo, ancho, z_max, z_min) en metros por tipo; h = altura del techo."""
    return {
        "chair": ((0.35, 0.55), (0.35, 0.55), (0.80, 1.05), (0.0, 0.1)),
        "student_desk": ((0.45, 0.95), (0.35, 0.75), (0.65, 0.80), (0.0, 0.1)),
        "teacher_desk": ((0.95, 2.20), (0.50, 1.10), (0.65, 0.85), (0.0, 0.1)),
        "shelf": ((0.50, 2.50), (0.25, 0.65), (0.90, 2.40), (0.0, 0.1)),
        "column": ((0.15, 0.80), (0.15, 0.80), (0.85 * h, h + 0.5), (0.0, 0.1)),
        "wall": ((1.00, 50.0), (0.0, 0.30), (1.80, h + 0.5), (0.0, 0.1)),
        "door": ((0.60, 1.30), (0.0, 0.15), (1.80, 2.40), (0.0, 0.15)),
        "whiteboard": ((0.80, 6.00), (0.0, 0.15), (1.50, 2.60), (0.50, 1.20)),
    }


WALL_MOUNTED = {"door", "whiteboard"}  # solo plausibles pegados a una pared
SNAP_TO_WALL = {"door", "whiteboard", "column", "shelf"}


def _fit(v: float, lo: float, hi: float) -> float:
    """1 dentro del rango; decae linealmente a 0 fuera de él."""
    tol = 0.1 + 0.2 * min(hi - lo, 1.0)
    d = max(lo - v, v - hi, 0.0)
    return max(0.0, 1.0 - d / tol)


@dataclass
class _Cluster:
    pts: np.ndarray  # (n, 3), ya en el marco del salón
    type: ObjectType = "other"
    score: float = 0.0

    def dims(self) -> tuple[float, float, float, float]:
        rect = minimum_rotated_rectangle(MultiPoint(self.pts[:, :2]))
        xy = np.asarray(rect.exterior.coords) if isinstance(rect, Polygon) else self.pts[:2, :2]
        e = [float(np.linalg.norm(xy[i + 1] - xy[i])) for i in range(min(2, len(xy) - 1))]
        e += [0.0] * (2 - len(e))
        z = self.pts[:, 2]
        return max(e), min(e), float(np.percentile(z, 99.5)), float(np.percentile(z, 0.5))


def _classify(c: _Cluster, room_w: float, room_d: float, h: float) -> None:
    length, width, z_max, z_min = c.dims()
    x0, y0 = c.pts[:, :2].min(axis=0)
    x1, y1 = c.pts[:, :2].max(axis=0)
    near_wall = min(x0, y0, room_w - x1, room_d - y1) < NEAR_WALL
    best: tuple[float, ObjectType] = (0.0, "other")
    for kind, ranges in _rules(h).items():
        s = math.prod(
            _fit(v, *r) for v, r in zip((length, width, z_max, z_min), ranges, strict=True)
        )
        if kind in WALL_MOUNTED and not near_wall:
            s *= 0.3
        best = max(best, (s, kind))
    c.score, c.type = best if best[0] >= 0.4 else (best[0], "other")


# ---------------------------------------------------------------- carga


def _check_gltf_uris(data: bytes) -> None:
    """glTF de texto: solo se aceptan buffers/imágenes embebidos (data:)."""
    try:
        doc = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("El archivo .gltf no es JSON válido") from exc
    for key in ("buffers", "images"):
        for item in doc.get(key, []) if isinstance(doc, dict) else []:
            uri = item.get("uri") if isinstance(item, dict) else None
            if isinstance(uri, str) and not uri.startswith("data:"):
                raise ValueError(
                    "El .gltf referencia archivos externos; usa .glb o datos embebidos"
                )


def _load(ext: str, data: bytes) -> tuple[np.ndarray, np.ndarray | None]:
    """Devuelve (puntos, normales|None) en el marco del archivo."""
    if ext == "gltf":
        _check_gltf_uris(data)
    try:
        loaded = trimesh.load(io.BytesIO(data), file_type=ext, process=False)
    except Exception as exc:  # trimesh lanza tipos muy variados ante basura
        raise ValueError(f"No se pudo leer el archivo .{ext}: {exc}") from exc
    if isinstance(loaded, trimesh.Scene):
        if len(loaded.graph.nodes_geometry) > MAX_INSTANCES:
            raise ValueError("La escena tiene demasiados nodos")
        geoms = [g for g in loaded.geometry.values()]
        if sum(len(getattr(g, "vertices", [])) for g in geoms) > MAX_VERTICES:
            raise ValueError(f"El modelo supera {MAX_VERTICES:,} vértices")
        geoms = loaded.dump()
    else:
        geoms = [loaded]
    meshes = [g for g in geoms if isinstance(g, trimesh.Trimesh) and len(g.faces)]
    clouds = [g for g in geoms if isinstance(g, trimesh.PointCloud)]
    if sum(len(g.vertices) for g in meshes + clouds) > MAX_VERTICES:  # type: ignore[operator]
        raise ValueError(f"El modelo supera {MAX_VERTICES:,} vértices")
    if meshes:
        mesh: trimesh.Trimesh = trimesh.util.concatenate(meshes)  # type: ignore[assignment]
        if len(mesh.faces) > MAX_FACES:
            raise ValueError(f"El modelo supera {MAX_FACES:,} caras")
        if mesh.area <= 0:
            raise ValueError("La malla no tiene superficie")
        pts, idx = trimesh.sample.sample_surface(mesh, SAMPLE_POINTS, seed=0)
        return np.asarray(pts, float), np.asarray(mesh.face_normals[idx], float)
    if clouds:
        pts = np.vstack([np.asarray(c.vertices, float) for c in clouds])
        if len(pts) > MAX_CLOUD_POINTS:
            pts = pts[np.random.default_rng(0).choice(len(pts), MAX_CLOUD_POINTS, replace=False)]
        return pts, None
    raise ValueError("El archivo no contiene ninguna malla ni nube de puntos")


# ---------------------------------------------------------------- geometría


def _rot_z(deg: float) -> np.ndarray:
    a = math.radians(deg)
    return np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])


def _up_axis(ext: str, pts: np.ndarray, nrm: np.ndarray) -> np.ndarray:
    if ext in ("glb", "gltf"):
        return np.array([0.0, 1.0, 0.0])  # la especificación glTF fija Y arriba
    # Piso + techo suelen ser la mayor superficie con normal alineada a un eje.
    i = int(np.argmax([(np.abs(nrm[:, k]) > 0.95).mean() for k in range(3)]))
    # Signo: los muebles (puntos no horizontales, sin contar paredes simétricas) están abajo.
    u = pts[np.abs(nrm[:, i]) < 0.5, i]
    lo, hi = pts[:, i].min(), pts[:, i].max()
    up = np.zeros(3)
    up[i] = 1.0 if len(u) == 0 or u.mean() <= (lo + hi) / 2 else -1.0
    return up


def _wall_coord(v: np.ndarray, lo: bool) -> float:
    p = float(np.percentile(v, 1 if lo else 99))
    near = v[np.abs(v - p) < WALL_BAND]
    return float(np.median(near)) if len(near) else p


def _to_room_frame(
    ext: str, pts: np.ndarray, nrm: np.ndarray | None
) -> tuple[np.ndarray, float, float, float]:
    """Devuelve (puntos de muebles en el marco del salón, ancho, fondo, altura techo)."""
    import open3d as o3d  # pesado: se carga solo al importar mallas

    o3d.utility.random.seed(0)
    pcd = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(pts))
    if nrm is not None:
        pcd.normals = o3d.utility.Vector3dVector(nrm)
    pcd = pcd.voxel_down_sample(VOXEL)
    if nrm is None:
        pcd.estimate_normals(o3d.geometry.KDTreeSearchParamHybrid(radius=0.1, max_nn=30))
    pts = np.asarray(pcd.points)
    nrm = np.asarray(pcd.normals)
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
    if len(pts) < 500:
        raise ValueError("El escaneo tiene muy pocos puntos para reconstruir el salón")

    # 1) eje vertical → Z
    r = trimesh.geometry.align_vectors(_up_axis(ext, pts, nrm), [0, 0, 1])[:3, :3]
    pts, nrm = pts @ r.T, nrm @ r.T

    # 2) piso por RANSAC entre los puntos bajos y horizontales
    z = pts[:, 2]
    low = (z < z.min() + 0.15 * np.ptp(z) + 0.05) & (np.abs(nrm[:, 2]) > 0.9)
    if low.sum() < 100:
        raise ValueError("No se encontró el piso en el escaneo")
    sub = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(pts[low]))
    plane, inliers = sub.segment_plane(distance_threshold=0.02, ransac_n=3, num_iterations=1000)
    n = np.asarray(plane[:3]) / np.linalg.norm(plane[:3])
    r = trimesh.geometry.align_vectors(n if n[2] > 0 else -n, [0, 0, 1])[:3, :3]
    pts, nrm = pts @ r.T, nrm @ r.T
    pts[:, 2] -= np.median(pts[low][inliers][:, 2])
    height = float(np.percentile(pts[:, 2], 99.5))
    if height < 1.5:
        raise ValueError("No parece un salón: la altura detectada es menor a 1.5 m")

    # 3) paredes dominantes → X/Y (media circular del ángulo de las normales módulo 90°)
    th = np.arctan2(nrm[:, 1], nrm[:, 0])[np.abs(nrm[:, 2]) < 0.2]
    ang = math.degrees(math.atan2(np.sin(4 * th).sum(), np.cos(4 * th).sum()) / 4)
    r = _rot_z(-ang)
    pts, nrm = pts @ r.T, nrm @ r.T

    # 4) contorno rectangular a partir de los puntos de pared
    z = pts[:, 2]
    mid = (z > 0.2) & (z < height - 0.2)
    lims = []
    for k in (0, 1):
        v = pts[mid & (np.abs(nrm[:, k]) > 0.9), k]
        v = v if len(v) > 50 else pts[:, k]
        lims.append((_wall_coord(v, True), _wall_coord(v, False)))
    (x0, x1), (y0, y1) = lims
    keep = (z > FLOOR_BAND) & (z < height - 0.05)
    keep &= (pts[:, 0] > x0 + WALL_BAND) & (pts[:, 0] < x1 - WALL_BAND)
    keep &= (pts[:, 1] > y0 + WALL_BAND) & (pts[:, 1] < y1 - WALL_BAND)
    out = pts[keep] - np.array([x0, y0, 0.0])
    return out, x1 - x0, y1 - y0, height


def _dbscan(pts: np.ndarray, eps: float) -> list[np.ndarray]:
    import open3d as o3d

    if len(pts) == 0:
        return []
    pcd = o3d.geometry.PointCloud(o3d.utility.Vector3dVector(pts))
    labels = np.asarray(pcd.cluster_dbscan(eps=eps, min_points=4))
    groups = _merge_stacked([pts[labels == k] for k in range(labels.max() + 1)])
    return [g for g in groups if len(g) >= MIN_CLUSTER_POINTS and np.ptp(g[:, 2]) > 0.05]


def _merge_stacked(groups: list[np.ndarray]) -> list[np.ndarray]:
    """Une fragmentos superpuestos en planta (patas que DBSCAN separó de su cubierta, etc.)."""
    if len(groups) < 2:
        return groups
    lo = np.array([g[:, :2].min(axis=0) for g in groups])
    hi = np.array([g[:, :2].max(axis=0) for g in groups])
    area = np.maximum(np.prod(hi - lo, axis=1), 1e-4)
    size = np.clip(np.minimum(hi[:, None], hi[None]) - np.maximum(lo[:, None], lo[None]), 0, None)
    overlap = np.prod(size, axis=2) > 0.5 * np.minimum(area[:, None], area[None])
    root = list(range(len(groups)))

    def find(i: int) -> int:
        while root[i] != i:
            i = root[i]
        return i

    for i, j in np.argwhere(np.triu(overlap, 1)):
        root[find(int(i))] = find(int(j))
    merged: dict[int, list[np.ndarray]] = {}
    for i, g in enumerate(groups):
        merged.setdefault(find(i), []).append(g)
    return [np.vstack(parts) for parts in merged.values()]


def _clusters(pts: np.ndarray, w: float, d: float, h: float) -> list[_Cluster]:
    """DBSCAN; un cluster que encaja mal se reintenta con eps/2 (p. ej. silla pegada a mesa)."""
    result = []
    for g in _dbscan(pts, DBSCAN_EPS):
        c = _Cluster(g)
        _classify(c, w, d, h)
        if c.score < 0.9:
            parts = [_Cluster(p) for p in _dbscan(g, DBSCAN_EPS / 2)]
            for p in parts:
                _classify(p, w, d, h)
            if len(parts) >= 2 and min(p.score for p in parts) > c.score:
                result += parts
                continue
        result.append(c)
    return result


def _rect(x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _facing(c: _Cluster, desks: list[np.ndarray]) -> float:
    """Hacia dónde mira el alumno: lejos del respaldo; si no se nota, hacia la mesa más cercana."""
    center = c.pts[:, :2].mean(axis=0)
    z0, z1 = c.pts[:, 2].min(), c.pts[:, 2].max()
    back = c.pts[c.pts[:, 2] > z0 + 0.65 * (z1 - z0), :2]
    v = center - back.mean(axis=0) if len(back) else np.zeros(2)
    if np.linalg.norm(v) < 0.03 and desks:
        v = min(desks, key=lambda p: float(np.linalg.norm(p - center))) - center
    return round(math.degrees(math.atan2(v[1], v[0])) % 360, 1) if np.any(v) else 90.0


def import_mesh(name: str, ext: str, data: bytes) -> Room25D:
    pts, nrm = _load(ext, data)
    if not np.isfinite(pts).all():
        raise ValueError("El archivo contiene coordenadas no finitas")
    furniture, w, d, h = _to_room_frame(ext, pts, nrm)
    clusters = _clusters(furniture, w, d, h)

    # Pizarra en y=0 (convención de los samples): rota el salón en múltiplos de 90°.
    boards = [c for c in clusters if c.type == "whiteboard"]
    if boards:
        cx, cy = max(boards, key=lambda c: c.score).pts[:, :2].mean(axis=0)
        side = int(np.argmin([cy, w - cx, d - cy, cx]))  # abajo, derecha, arriba, izquierda
        r = _rot_z((0, -90, 180, 90)[side])
        for c in clusters:
            c.pts = c.pts @ r.T
        corners = (np.array([[0, 0, 0], [w, d, 0]]) @ r.T)[:, :2]
        lo = corners.min(axis=0)
        for c in clusters:
            c.pts[:, :2] -= lo
        w, d = np.abs(corners[1] - corners[0])

    desks = [c.pts[:, :2].mean(axis=0) for c in clusters if c.type.endswith("desk")]
    objects: list[RoomObject] = []
    counts: dict[str, int] = {}
    for c in sorted(
        clusters, key=lambda c: (c.type, round(c.pts[:, 1].min(), 1), c.pts[:, 0].min())
    ):
        _, _, z_max, z_min = c.dims()
        z_min = 0.0 if z_min < FLOOR_BAND + 0.05 else round(z_min, 3)
        if c.type in SNAP_TO_WALL:
            x0, y0 = c.pts[:, :2].min(axis=0)
            x1, y1 = c.pts[:, :2].max(axis=0)
            x0, y0 = (0.0 if x0 < NEAR_WALL else x0), (0.0 if y0 < NEAR_WALL else y0)
            x1, y1 = (w if w - x1 < NEAR_WALL else x1), (d if d - y1 < NEAR_WALL else y1)
            fp = _rect(*(round(float(v), 3) for v in (x0, y0, x1, y1)))
        else:
            rect = minimum_rotated_rectangle(MultiPoint(c.pts[:, :2]))
            if not isinstance(rect, Polygon) or rect.area < 1e-4:
                continue
            fp = [(round(x, 3), round(y, 3)) for x, y in list(rect.exterior.coords)[:-1]]
        counts[c.type] = counts.get(c.type, 0) + 1
        seat = None
        if c.type == "chair":
            cx, cy = c.pts[:, :2].mean(axis=0)
            seat = SeatSlot(position=(round(cx, 3), round(cy, 3)), facing_deg=_facing(c, desks))
        objects.append(
            RoomObject(
                id=f"{c.type}_{counts[c.type]:02d}",
                type=c.type,
                footprint=fp,
                z_min=z_min,
                z_max=max(round(z_max, 3), z_min + 0.01),
                blocks_vision=c.type not in ("door", "window"),
                seat_slot=seat,
                confidence=round(c.score if c.type != "other" else 0.3, 2),
            )
        )
    return Room25D(name=name, boundary=_rect(0.0, 0.0, round(w, 3), round(d, 3)), objects=objects)
