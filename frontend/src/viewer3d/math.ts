// Lógica pura del visor 3D (sin React ni WebGL) para poder testearla.
//
// Convención única de ejes:
//   mundo AulaVision (x, y, z), Z hacia arriba, metros
//   → three.js (x, z, -y), Y hacia arriba.
// Equivale a rotar -90° alrededor de X, que es lo que hace el grupo raíz de la escena
// (WORLD_TO_THREE_ROTATION): dentro de ese grupo se dibuja todo en coordenadas del mundo.

import type { Room25D, VisibilityGrid } from '../api/types'

export type Vec3 = [number, number, number]

export const WORLD_TO_THREE_ROTATION: Vec3 = [-Math.PI / 2, 0, 0]

export const WALL_HEIGHT = 2.8
export const MAX_FOV_DEG = 150

export function worldToThree(x: number, y: number, z = 0): Vec3 {
  return [x, z, -y]
}

export function threeToWorld(tx: number, ty: number, tz: number): Vec3 {
  return [tx, -tz, ty]
}

const deg = (r: number) => (r * 180) / Math.PI
const rad = (d: number) => (d * Math.PI) / 180

/** Convierte fov horizontal (el del observador) a fov vertical de three, limitándolo a MAX_FOV_DEG. */
export function horizontalToVerticalFov(hFovDeg: number, aspect: number): { vFovDeg: number; clamped: boolean } {
  const clamped = hFovDeg > MAX_FOV_DEG
  const h = Math.min(hFovDeg, MAX_FOV_DEG)
  return { vFovDeg: deg(2 * Math.atan(Math.tan(rad(h) / 2) / aspect)), clamped }
}

/** Dirección de la mirada (vector unitario en three) para facing_deg (0°=+X, antihorario) y una inclinación hacia abajo. */
export function gazeDirection(facingDeg: number, tiltDownDeg = 0): Vec3 {
  const f = rad(facingDeg)
  const t = rad(tiltDownDeg)
  return worldToThree(Math.cos(f) * Math.cos(t), Math.sin(f) * Math.cos(t), -Math.sin(t))
}

export interface Framing {
  target: Vec3
  position: Vec3
}

/** Encuadre orbital inicial: mira al centro del salón desde el lado de y mínima, elevado. */
export function computeFraming(boundary: Room25D['boundary']): Framing {
  const xs = boundary.map((p) => p[0])
  const ys = boundary.map((p) => p[1])
  const [minX, maxX, minY, maxY] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
  const cx = (minX + maxX) / 2
  const cy = (minY + maxY) / 2
  const size = Math.max(maxX - minX, maxY - minY, 1)
  return {
    target: worldToThree(cx, cy, 0),
    position: worldToThree(cx, minY - size * 0.6, size * 0.9),
  }
}

export type RGB = [number, number, number]

const RED: RGB = [220, 38, 38]
const YELLOW: RGB = [234, 179, 8]
const GREEN: RGB = [22, 163, 74]

/** 0 (no visible) → rojo, 0.5 → amarillo, 1 (visible) → verde. */
export function visibilityColor(v: number): RGB {
  const c = Math.min(1, Math.max(0, v))
  const [a, b, t] = c < 0.5 ? [RED, YELLOW, c * 2] : [YELLOW, GREEN, (c - 0.5) * 2]
  return [0, 1, 2].map((i) => Math.round(a[i] + (b[i] - a[i]) * t)) as RGB
}

/**
 * Datos RGBA (cols × rows) para una DataTexture. La fila 0 de la grilla (y más baja) queda
 * en la primera fila de la textura (v = 0), que es la de abajo en un PlaneGeometry.
 * null (fuera del salón) → alpha 0.
 */
export function heatmapPixels(grid: VisibilityGrid, alpha = 200): Uint8Array {
  const data = new Uint8Array(grid.cols * grid.rows * 4)
  for (let r = 0; r < grid.rows; r++) {
    for (let c = 0; c < grid.cols; c++) {
      const v = grid.values[r]?.[c]
      if (v == null) continue
      const i = (r * grid.cols + c) * 4
      const [R, G, B] = visibilityColor(v)
      data[i] = R
      data[i + 1] = G
      data[i + 2] = B
      data[i + 3] = alpha
    }
  }
  return data
}
