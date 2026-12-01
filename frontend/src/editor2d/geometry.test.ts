import { describe, expect, it } from 'vitest'
import type { Room25D, RoomObject } from '../api/types'
import {
  allIds,
  canvasToWorld,
  centroid,
  duplicateRow,
  fitView,
  placeStudent,
  removeIds,
  replaceObjects,
  rotateObject,
  rowOf,
  screenToWorld,
  translateObject,
  uniqueId,
  worldToCanvas,
  worldToScreen,
  zoomAt,
  type Vec2,
} from './geometry'
import sampleRaw from '../../../samples/aula_estandar.json?raw'

const sample = (): Room25D => JSON.parse(sampleRaw)

const close = (a: Vec2, b: Vec2) => {
  expect(a[0]).toBeCloseTo(b[0], 6)
  expect(a[1]).toBeCloseTo(b[1], 6)
}

describe('coordenadas mundo ↔ lienzo', () => {
  it('invierte Y y vuelve', () => {
    const [, cy] = worldToCanvas([1, 2])
    expect(cy).toBeLessThan(0) // Y arriba en mundo = más arriba (menor y) en pantalla
    close(canvasToWorld(worldToCanvas([1.23, -4.5])), [1.23, -4.5])
  })
  it('pantalla con zoom/pan ida y vuelta', () => {
    const v = { scale: 1.7, x: 120, y: 480 }
    close(screenToWorld(worldToScreen([3.3, 2.1], v), v), [3.3, 2.1])
  })
  it('zoomAt mantiene fijo el punto bajo el cursor', () => {
    const v = { scale: 1, x: 10, y: 300 }
    const at: Vec2 = [200, 150]
    const w = screenToWorld(at, v)
    close(worldToScreen(w, zoomAt(v, at, 1.5)), at)
  })
  it('fitView centra el salón en pantalla', () => {
    const v = fitView([[0, 0], [8, 0], [8, 6], [0, 6]], 800, 600)
    close(worldToScreen([4, 3], v), [400, 300])
  })
})

describe('huellas', () => {
  const chair: RoomObject = {
    id: 'c',
    type: 'chair',
    footprint: [[0, 0], [2, 0], [2, 1], [0, 1]],
    z_max: 0.85,
    seat_slot: { position: [1.5, 0.5], facing_deg: 270 },
  }
  it('rota alrededor del centroide y actualiza seat_slot', () => {
    const r = rotateObject(chair, 90)
    close(centroid(r.footprint as Vec2[]), [1, 0.5])
    close(r.footprint[0] as Vec2, [1.5, -0.5])
    close(r.seat_slot!.position as Vec2, [1, 1])
    expect(r.seat_slot!.facing_deg).toBe(0)
  })
  it('traslada huella y asiento', () => {
    const t = translateObject(chair, [1, 2])
    close(t.footprint[2] as Vec2, [3, 3])
    close(t.seat_slot!.position as Vec2, [2.5, 2.5])
  })
})

describe('ids', () => {
  it('uniqueId no repite', () => {
    const taken = new Set(['desk', 'desk_2'])
    expect(uniqueId('desk', taken)).toBe('desk_3')
    expect(uniqueId('desk', taken)).toBe('desk_4')
    expect(uniqueId('nuevo', taken)).toBe('nuevo')
  })
})

describe('duplicar fila', () => {
  it('copia mesas+sillas de la fila con ids únicos, una fila más atrás', () => {
    const room = sample()
    const row = rowOf(room, ['desk_01'])
    expect(row.length).toBe(12) // 6 mesas + 6 sillas en la primera fila
    const { room: next, ids } = duplicateRow(room, ['desk_01'])
    expect(ids.length).toBe(12)
    const all = [...(next.objects ?? []), ...(next.people ?? [])].map((o) => o.id)
    expect(new Set(all).size).toBe(all.length)
    const copy = next.objects!.find((o) => o.id === ids[0])!
    const orig = room.objects!.find((o) => o.id === row[0])!
    expect(copy.footprint[0][1] - orig.footprint[0][1]).toBeCloseTo(0.9)
    expect(next.people!.length).toBe(room.people!.length) // no duplica alumnos
  })
})

describe('alumnos y sillas', () => {
  const room = (): Room25D => ({
    name: 't',
    boundary: [[0, 0], [5, 0], [5, 5]],
    objects: [{ id: 'chair_1', type: 'chair', footprint: [[1, 1], [1.4, 1], [1.4, 1.4], [1, 1.4]], z_max: 0.85, seat_slot: { position: [1.2, 1.2] } }],
    people: [],
  })
  it('coloca un alumno en una silla libre y no dos', () => {
    const r1 = placeStudent(room(), 'chair_1')
    expect(r1.people).toEqual([{ id: 'st_chair_1', role: 'student', position: [1.2, 1.2], seat_id: 'chair_1', posture: 'seated' }])
    expect(placeStudent(r1, 'chair_1')).toBe(r1)
    expect(placeStudent(r1, 'nope')).toBe(r1)
  })
  it('el alumno se mueve con su silla y se borra con ella', () => {
    const r1 = placeStudent(room(), 'chair_1')
    const moved = replaceObjects(r1, [translateObject(r1.objects![0], [1, 0])])
    close(moved.people![0].position as Vec2, [2.2, 1.2])
    const del = removeIds(moved, ['chair_1'])
    expect(del.people).toEqual([])
    expect(allIds(del).size).toBe(0)
  })
})
