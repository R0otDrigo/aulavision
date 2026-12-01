// Acciones de edición compartidas por toolbar, paleta y atajos de teclado.
import type { Type } from '../api/types'
import { useStore } from '../store'
import { allIds, bbox, duplicate, duplicateRow, makeObject, makeObserver, removeIds, replaceObjects, round, rowOf, snap, translateObject, type Vec2 } from './geometry'

const st = () => useStore.getState()

/** Centro del salón (punto de inserción por defecto). */
function roomCenter(): Vec2 {
  const [x0, y0, x1, y1] = bbox(st().room.boundary as Vec2[])
  const step = st().snapStep || 0.05
  return [snap((x0 + x1) / 2, step), snap((y0 + y1) / 2, step)]
}

export function addObject(type: Type) {
  const s = st()
  const obj = makeObject(type, roomCenter(), allIds(s.room))
  s.updateRoom((r) => ({ ...r, objects: [...(r.objects ?? []), obj] }))
  s.select([obj.id])
  s.setTool('select')
}

export function addObserver() {
  const s = st()
  const obs = makeObserver(roomCenter(), allIds(s.room))
  s.updateRoom((r) => ({ ...r, observers: [...(r.observers ?? []), obs] }))
  s.select([obs.id])
  s.setTool('select')
}

export function deleteSelection() {
  const s = st()
  if (!s.selection.length) return
  s.updateRoom((r) => removeIds(r, s.selection))
  s.select([])
}

export function duplicateSelection() {
  const s = st()
  if (!s.selection.length) return
  const res = duplicate(s.room, s.selection, [0.3, -0.3])
  if (!res.ids.length) return
  s.updateRoom(() => res.room)
  s.select(res.ids)
}

export function duplicateRowSelection() {
  const s = st()
  if (!s.selection.length) return
  const res = duplicateRow(s.room, s.selection)
  if (!res.ids.length) return
  s.updateRoom(() => res.room)
  s.select(res.ids)
}

export function selectRow() {
  const s = st()
  const ids = rowOf(s.room, s.selection)
  if (ids.length) s.select(ids)
}

/** Desplaza objetos y observadores seleccionados (flechas del teclado). */
export function nudgeSelection([dx, dy]: Vec2) {
  const s = st()
  const sel = new Set(s.selection)
  if (!sel.size) return
  s.updateRoom((r) => {
    const moved = (r.objects ?? []).filter((o) => sel.has(o.id)).map((o) => translateObject(o, [dx, dy]))
    const next = replaceObjects(r, moved)
    return {
      ...next,
      observers: (r.observers ?? []).map((o) => (sel.has(o.id) ? { ...o, position: [round(o.position[0] + dx), round(o.position[1] + dy)] } : o)),
    }
  })
}
