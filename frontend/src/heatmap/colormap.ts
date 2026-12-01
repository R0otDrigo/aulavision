// Colormap y consulta de la grilla de visibilidad (lógica pura).
import type { VisibilityGrid } from '../api/types'

export type RGBA = [number, number, number, number]

const ALPHA = 140 // ~55 % de opacidad

/** 0 = rojo (no visible) → 0.5 amarillo → 1 = verde (visible). null = transparente. */
export function visibilityColor(v: number | null): RGBA {
  if (v === null || Number.isNaN(v)) return [0, 0, 0, 0]
  const t = Math.min(1, Math.max(0, v))
  const red: RGBA = [220, 38, 38, ALPHA]
  const yellow: RGBA = [234, 179, 8, ALPHA]
  const green: RGBA = [22, 163, 74, ALPHA]
  const [a, b, k] = t < 0.5 ? [red, yellow, t * 2] : [yellow, green, (t - 0.5) * 2]
  return a.map((c, i) => Math.round(c + (b[i] - c) * k)) as RGBA
}

/** Pixeles RGBA de la grilla; fila 0 de la imagen = y más alta (la grilla tiene row 0 = y más baja). */
export function gridPixels(g: VisibilityGrid): Uint8ClampedArray {
  const px = new Uint8ClampedArray(g.cols * g.rows * 4)
  for (let r = 0; r < g.rows; r++) {
    const row = g.values[r] ?? []
    const imgRow = g.rows - 1 - r
    for (let c = 0; c < g.cols; c++) px.set(visibilityColor(row[c] ?? null), (imgRow * g.cols + c) * 4)
  }
  return px
}

/** Valor de la celda que contiene el punto (metros), o undefined fuera de la grilla. */
export function cellAt(g: VisibilityGrid, [x, y]: [number, number]): { row: number; col: number; value: number | null } | undefined {
  const col = Math.floor((x - g.origin[0]) / g.resolution)
  const row = Math.floor((y - g.origin[1]) / g.resolution)
  if (col < 0 || row < 0 || col >= g.cols || row >= g.rows) return undefined
  return { row, col, value: g.values[row]?.[col] ?? null }
}
