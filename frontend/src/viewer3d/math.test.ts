import { describe, expect, it } from 'vitest'
import {
  computeFraming,
  gazeDirection,
  heatmapPixels,
  horizontalToVerticalFov,
  threeToWorld,
  worldToThree,
} from './math'

const close = (a: number[], b: number[]) => a.forEach((v, i) => expect(v).toBeCloseTo(b[i], 6))

describe('conversión de coordenadas', () => {
  it('mundo (x, y, z) → three (x, z, -y) y vuelta', () => {
    expect(worldToThree(1, 2, 3)).toEqual([1, 3, -2])
    expect(threeToWorld(...worldToThree(1, 2, 3))).toEqual([1, 2, 3])
  })
  it('Z mundo es Y three (arriba)', () => {
    expect(worldToThree(0, 0, 2.8)[1]).toBe(2.8)
  })
})

describe('fov vertical', () => {
  it('aspect 1 conserva el fov', () => {
    close([horizontalToVerticalFov(90, 1).vFovDeg], [90])
  })
  it('90° horizontal con aspect 16/9', () => {
    const { vFovDeg, clamped } = horizontalToVerticalFov(90, 16 / 9)
    close([vFovDeg], [(2 * Math.atan(9 / 16) * 180) / Math.PI])
    expect(clamped).toBe(false)
  })
  it('limita fov > 150°', () => {
    const r = horizontalToVerticalFov(200, 2)
    expect(r.clamped).toBe(true)
    close([r.vFovDeg], [horizontalToVerticalFov(150, 2).vFovDeg])
  })
})

describe('dirección de la mirada', () => {
  it('0° mira a +X', () => close(gazeDirection(0), [1, 0, 0]))
  it('90° mira a +Y mundo = -Z three', () => close(gazeDirection(90), [0, 0, -1]))
  it('180° mira a -X', () => close(gazeDirection(180), [-1, 0, 0]))
  it('inclinación hacia abajo baja la Y three', () => {
    const d = gazeDirection(90, 30)
    close(d, [0, -0.5, -Math.cos(Math.PI / 6)])
  })
})

describe('encuadre de cámara', () => {
  it('mira al centro y queda por encima y del lado de y mínima', () => {
    const f = computeFraming([[0, 0], [8, 0], [8, 6], [0, 6]])
    expect(f.target).toEqual([4, 0, -3])
    expect(f.position[0]).toBe(4)
    expect(f.position[1]).toBeGreaterThan(0)
    expect(f.position[2]).toBeGreaterThan(0) // y mundo < 0 → z three > 0
  })
  it('escala con el tamaño del salón', () => {
    const small = computeFraming([[0, 0], [4, 0], [4, 4]])
    const big = computeFraming([[0, 0], [20, 0], [20, 20]])
    expect(big.position[1]).toBeGreaterThan(small.position[1])
  })
})

describe('textura del heatmap', () => {
  const grid = { origin: [0, 0] as [number, number], resolution: 1, cols: 3, rows: 2, values: [[0, 1, null], [0.5, null, 1]] }
  const px = heatmapPixels(grid)
  const at = (r: number, c: number) => Array.from(px.slice((r * 3 + c) * 4, (r * 3 + c) * 4 + 4))

  it('tamaño cols × rows × 4', () => expect(px.length).toBe(24))
  it('0 rojo, 1 verde, 0.5 amarillo', () => {
    expect(at(0, 0)).toEqual([220, 38, 38, 200])
    expect(at(0, 1)).toEqual([22, 163, 74, 200])
    expect(at(1, 0)).toEqual([234, 179, 8, 200])
  })
  it('null → alpha 0', () => {
    expect(at(0, 2)[3]).toBe(0)
    expect(at(1, 1)[3]).toBe(0)
  })
})
