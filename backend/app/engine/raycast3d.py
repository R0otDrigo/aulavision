"""Modo 3D: raycasting con Open3D sobre una malla (la del Room25D extruido o una externa).

Sirve para validar el modo 2.5D y para mallas reales (escaneos) que no son prismas.
"""

from typing import Any

import numpy as np
import trimesh

from app.core.room25d import Room25D
from app.engine.visibility import (
    Obstacle,
    build_obstacles,
    in_view,
    make_grid,
    observer_weights,
    skip_for_observer,
)

T_EPS = 1e-6  # impactos en t≈0 o t≈1 (superficie del ojo/objetivo) no cuentan


def _prism(ring: np.ndarray, z0: float, z1: float) -> tuple[np.ndarray, np.ndarray]:
    """Prisma de un polígono convexo CCW: tapas en abanico + caras laterales."""
    m = len(ring)
    v = np.vstack([np.c_[ring, np.full(m, z0)], np.c_[ring, np.full(m, z1)]])
    f = [(0, i + 1, i) for i in range(1, m - 1)]  # tapa inferior
    f += [(m, m + i, m + i + 1) for i in range(1, m - 1)]  # tapa superior
    for i in range(m):
        j = (i + 1) % m
        f += [(i, j, m + j), (i, m + j, m + i)]
    return v, np.array(f)


def obstacle_mesh(o: Obstacle) -> tuple[np.ndarray, np.ndarray]:
    rings = [np.asarray(o.shape.exterior.coords)[:-1]] if o.center is not None else o.pieces
    vs, fs, off = [], [], 0
    for ring in rings:
        v, f = _prism(ring, o.z_min, o.z_max)
        vs.append(v)
        fs.append(f + off)
        off += len(v)
    return np.vstack(vs), np.vstack(fs)


def room_mesh(room: Room25D) -> trimesh.Trimesh:
    """Malla del salón extruido (útil para exportar o para pasar a visibility_3d)."""
    parts = [obstacle_mesh(o) for o in build_obstacles(room)]
    meshes = [trimesh.Trimesh(v, f, process=False) for v, f in parts]
    out = trimesh.util.concatenate(meshes) if meshes else trimesh.Trimesh()
    assert isinstance(out, trimesh.Trimesh)
    return out


def _t(a: Any, dtype: type) -> Any:
    import open3d as o3d

    return o3d.core.Tensor.from_numpy(np.ascontiguousarray(a, dtype))


def visibility_3d(room: Room25D, mesh: trimesh.Trimesh | None = None) -> np.ndarray:
    """Visibilidad combinada (rows×cols, NaN fuera del contorno) por raycasting 3D.

    Sin malla: cada obstáculo es una geometría separada, y se aplican las mismas exclusiones
    que en 2.5D (obstáculo que contiene al objetivo o al observador). Con malla externa no hay
    identidad de obstáculos: cuenta cualquier impacto estrictamente entre ojo y objetivo.
    """
    import open3d as o3d  # opcional (extra [scan]); import perezoso

    cfg = room.analysis_config
    grid = make_grid(room)
    scene = o3d.t.geometry.RaycastingScene()
    obstacles = build_obstacles(room) if mesh is None else []
    gid_to_k: dict[int, int] = {}
    if mesh is None:
        for k, o in enumerate(obstacles):
            v, f = obstacle_mesh(o)
            gid_to_k[scene.add_triangles(_t(v, np.float32), _t(f, np.uint32))] = k
    elif len(mesh.faces):
        scene.add_triangles(_t(mesh.vertices, np.float32), _t(mesh.faces, np.uint32))
    # contains[k, celda]: el objetivo cae en la huella del obstáculo k → se ignora.
    contains = np.array([o.covers_xy(grid.xs, grid.ys) for o in obstacles]).reshape(
        -1, grid.xs.size
    )
    lut = np.full(max(gid_to_k, default=-1) + 2, -1)
    for gid, k in gid_to_k.items():
        lut[gid] = k

    combined = np.zeros(grid.xs.size)
    for obs, w in zip(room.observers, observer_weights(room.observers), strict=True):
        idx = np.flatnonzero(grid.inside & in_view(obs, grid.xs, grid.ys))
        if not idx.size:
            continue
        e = np.array([*obs.position, obs.eye_height])
        t = np.c_[grid.xs[idx], grid.ys[idx], np.full(idx.size, cfg.target_height)]
        rays = np.hstack([np.broadcast_to(e, t.shape), t - e])
        hits = scene.list_intersections(_t(rays, np.float32))
        splits = hits["ray_splits"].numpy()
        ray = np.repeat(np.arange(idx.size), np.diff(splits))
        t_hit = hits["t_hit"].numpy()
        ok = (t_hit > T_EPS) & (t_hit < 1 - T_EPS)
        if mesh is None:
            gid = hits["geometry_ids"].numpy().astype(np.int64)
            k = lut[np.minimum(gid, len(lut) - 1)]
            skip = np.array([skip_for_observer(o, obs, cfg.target_height) for o in obstacles])
            ok &= (k >= 0) & ~skip[k] & ~contains[k, idx[ray]]
        blocked = np.zeros(idx.size, bool)
        blocked[ray[ok]] = True
        combined[idx[~blocked]] += w
    return np.where(grid.inside, combined, np.nan).reshape(grid.rows, grid.cols)
