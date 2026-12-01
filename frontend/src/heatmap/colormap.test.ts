import { describe, expect, it } from 'vitest'
import type { VisibilityGrid } from '../api/types'
import { cellAt, gridPixels, visibilityColor } from './colormap'

describe('colormap', () => {
  it('rojo → amarillo → verde, null transparente', () => {
    expect(visibilityColor(null)[3]).toBe(0)
    const [r0, g0] = visibilityColor(0)
    const [r1, g1] = visibilityColor(1)
    expect(r0).toBeGreaterThan(g0) // rojo
    expect(g1).toBeGreaterThan(r1) // verde
    expect(visibilityColor(2)).toEqual(visibilityColor(1)) // satura
    expect(visibilityColor(0.5)[3]).toBeGreaterThan(0)
  })

  const grid: VisibilityGrid = { origin: [0, 0], resolution: 0.5, cols: 2, rows: 2, values: [[0, null], [1, 0.5]] }

  it('gridPixels pone la fila 0 (y baja) abajo en la imagen', () => {
    const px = gridPixels(grid)
    // Pixel (img fila 1, col 0) = values[0][0] = 0 → rojo.
    expect([...px.slice(8, 12)]).toEqual(visibilityColor(0))
    expect(px[15]).toBe(0) // values[0][1] = null → transparente
    expect([...px.slice(0, 4)]).toEqual(visibilityColor(1))
  })

  it('cellAt encuentra la celda o undefined fuera', () => {
    expect(cellAt(grid, [0.7, 0.2])).toEqual({ row: 0, col: 1, value: null })
    expect(cellAt(grid, [0.1, 0.9])?.value).toBe(1)
    expect(cellAt(grid, [-0.1, 0])).toBeUndefined()
    expect(cellAt(grid, [1.0, 0])).toBeUndefined()
  })
})
