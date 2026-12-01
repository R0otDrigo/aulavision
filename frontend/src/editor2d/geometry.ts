// Lógica pura del editor 2D: coordenadas, huellas, ids, filas y asientos.
import type { Observer, Person, Room25D, RoomObject, Type } from '../api/types'

export type Vec2 = [number, number]

/** Unidades de lienzo por metro (antes del zoom de la Stage). */
export const PX_PER_M = 50

/** Zoom/pan de la Stage de Konva: pantalla = lienzo * scale + (x, y). */
export interface View {
  scale: number
  x: number
  y: number
}

// Mundo: metros, Y hacia arriba. Lienzo: px, Y hacia abajo.
export const worldToCanvas = ([x, y]: Vec2): Vec2 => [x * PX_PER_M, -y * PX_PER_M]
export const canvasToWorld = ([cx, cy]: Vec2): Vec2 => [cx / PX_PER_M, -cy / PX_PER_M]

export const worldToScreen = (p: Vec2, v: View): Vec2 => {
  const [cx, cy] = worldToCanvas(p)
  return [cx * v.scale + v.x, cy * v.scale + v.y]
}
export const screenToWorld = ([sx, sy]: Vec2, v: View): Vec2 =>
  canvasToWorld([(sx - v.x) / v.scale, (sy - v.y) / v.scale])

/** Zoom manteniendo fijo el punto de pantalla `at`. */
export function zoomAt(v: View, at: Vec2, factor: number): View {
  const scale = Math.min(20, Math.max(0.1, v.scale * factor))
  const k = scale / v.scale
  return { scale, x: at[0] - (at[0] - v.x) * k, y: at[1] - (at[1] - v.y) * k }
}

/** Vista que encuadra el polígono en un área de w×h px con margen. */
export function fitView(points: Vec2[], w: number, h: number, margin = 40): View {
  const [minX, minY, maxX, maxY] = bbox(points)
  const cw = Math.max(maxX - minX, 0.5) * PX_PER_M
  const ch = Math.max(maxY - minY, 0.5) * PX_PER_M
  const scale = Math.max(0.1, Math.min((w - 2 * margin) / cw, (h - 2 * margin) / ch))
  // Centro del polígono en lienzo → centro de la pantalla.
  const [ccx, ccy] = worldToCanvas([(minX + maxX) / 2, (minY + maxY) / 2])
  return { scale, x: w / 2 - ccx * scale, y: h / 2 - ccy * scale }
}

export function bbox(points: Vec2[]): [number, number, number, number] {
  const xs = points.map((p) => p[0])
  const ys = points.map((p) => p[1])
  return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)]
}

export const snap = (v: number, step: number) => (step > 0 ? round(Math.round(v / step) * step) : v)
/** Redondeo a mm para no acumular basura de coma flotante. */
export const round = (v: number) => Math.round(v * 1000) / 1000
const roundPt = ([x, y]: Vec2): Vec2 => [round(x), round(y)]

/** Centroide de área del polígono (cae al promedio si el área es ~0). */
export function centroid(pts: Vec2[]): Vec2 {
  let a = 0
  let cx = 0
  let cy = 0
  for (let i = 0; i < pts.length; i++) {
    const [x0, y0] = pts[i]
    const [x1, y1] = pts[(i + 1) % pts.length]
    const f = x0 * y1 - x1 * y0
    a += f
    cx += (x0 + x1) * f
    cy += (y0 + y1) * f
  }
  if (Math.abs(a) < 1e-12) {
    return [pts.reduce((s, p) => s + p[0], 0) / pts.length, pts.reduce((s, p) => s + p[1], 0) / pts.length]
  }
  return [cx / (3 * a), cy / (3 * a)]
}

export function rotatePoint([x, y]: Vec2, deg: number, [ox, oy]: Vec2): Vec2 {
  const r = (deg * Math.PI) / 180
  const c = Math.cos(r)
  const s = Math.sin(r)
  const dx = x - ox
  const dy = y - oy
  return [ox + dx * c - dy * s, oy + dx * s + dy * c]
}

export const normDeg = (d: number) => round(((d % 360) + 360) % 360)

/** Rota la huella (y el seat_slot) alrededor del centroide; deg antihorario. */
export function rotateObject(o: RoomObject, deg: number): RoomObject {
  const c = centroid(o.footprint)
  const footprint = o.footprint.map((p) => roundPt(rotatePoint(p, deg, c))) as RoomObject['footprint']
  const seat_slot = o.seat_slot
    ? {
        position: roundPt(rotatePoint(o.seat_slot.position, deg, c)),
        facing_deg: normDeg((o.seat_slot.facing_deg ?? 90) + deg),
      }
    : o.seat_slot
  return { ...o, footprint, seat_slot }
}

export function translateObject(o: RoomObject, [dx, dy]: Vec2): RoomObject {
  const mv = ([x, y]: Vec2): Vec2 => roundPt([x + dx, y + dy])
  return {
    ...o,
    footprint: o.footprint.map(mv) as RoomObject['footprint'],
    seat_slot: o.seat_slot ? { ...o.seat_slot, position: mv(o.seat_slot.position) } : o.seat_slot,
  }
}

/** Todos los ids del salón (objetos, personas, observadores comparten espacio de ids). */
export const allIds = (room: Room25D) =>
  new Set([
    ...(room.objects ?? []).map((o) => o.id),
    ...(room.people ?? []).map((p) => p.id),
    ...(room.observers ?? []).map((o) => o.id),
  ])

/** `base`, o `base_2`, `base_3`… el primero libre. Añade el elegido a `taken`. */
export function uniqueId(base: string, taken: Set<string>): string {
  const stem = base.replace(/_\d+$/, '') || 'obj'
  let id = taken.has(base) ? '' : base
  for (let n = 2; !id; n++) if (!taken.has(`${stem}_${n}`)) id = `${stem}_${n}`
  taken.add(id)
  return id
}

/** Dónde se sienta un alumno en la silla: su seat_slot o, si no hay, el centroide. */
export const seatPosition = (chair: RoomObject): Vec2 =>
  roundPt(chair.seat_slot?.position ?? centroid(chair.footprint))

/** Mueve a las personas sentadas en `chairs` a la posición de asiento actual. */
export function syncSeated(people: Person[], chairs: RoomObject[]): Person[] {
  const byId = new Map(chairs.map((c) => [c.id, c]))
  return people.map((p) => {
    const c = p.seat_id ? byId.get(p.seat_id) : undefined
    return c ? { ...p, position: seatPosition(c) } : p
  })
}

/** Reemplaza objetos (por id) y arrastra con ellos a los alumnos sentados. */
export function replaceObjects(room: Room25D, changed: RoomObject[]): Room25D {
  const map = new Map(changed.map((o) => [o.id, o]))
  return {
    ...room,
    objects: (room.objects ?? []).map((o) => map.get(o.id) ?? o),
    people: syncSeated(room.people ?? [], changed),
  }
}

/** Sienta un alumno en una silla libre; devuelve el mismo room si no se puede. */
export function placeStudent(room: Room25D, chairId: string): Room25D {
  const chair = (room.objects ?? []).find((o) => o.id === chairId && o.type === 'chair')
  if (!chair || (room.people ?? []).some((p) => p.seat_id === chairId)) return room
  const id = uniqueId(`st_${chairId}`, allIds(room))
  const person: Person = { id, role: 'student', position: seatPosition(chair), seat_id: chairId, posture: 'seated' }
  return { ...room, people: [...(room.people ?? []), person] }
}

/** Borra objetos/personas/observadores; los alumnos sentados en sillas borradas se van con ellas. */
export function removeIds(room: Room25D, ids: Iterable<string>): Room25D {
  const del = new Set(ids)
  return {
    ...room,
    objects: (room.objects ?? []).filter((o) => !del.has(o.id)),
    people: (room.people ?? []).filter((p) => !del.has(p.id) && !(p.seat_id && del.has(p.seat_id))),
    observers: (room.observers ?? []).filter((o) => !del.has(o.id)),
  }
}

/** Copia objetos y observadores con ids nuevos, desplazados `offset`. Devuelve room e ids nuevos. */
export function duplicate(room: Room25D, ids: string[], offset: Vec2): { room: Room25D; ids: string[] } {
  const sel = new Set(ids)
  const taken = allIds(room)
  const newIds: string[] = []
  const objs = (room.objects ?? [])
    .filter((o) => sel.has(o.id))
    .map((o) => {
      const id = uniqueId(o.id, taken)
      newIds.push(id)
      return { ...translateObject(o, offset), id }
    })
  const obs = (room.observers ?? [])
    .filter((o) => sel.has(o.id))
    .map((o): Observer => {
      const id = uniqueId(o.id, taken)
      newIds.push(id)
      return { ...o, id, position: roundPt([o.position[0] + offset[0], o.position[1] + offset[1]]) }
    })
  return {
    room: { ...room, objects: [...(room.objects ?? []), ...objs], observers: [...(room.observers ?? []), ...obs] },
    ids: newIds,
  }
}

const ROW_TYPES = new Set<Type>(['student_desk', 'chair'])

/**
 * Fila de la selección: mesas y sillas a la misma altura (centroide ±tol) que lo seleccionado
 * o que la pieza del otro tipo más cercana (la silla de esa mesa, o la mesa de esa silla).
 */
export function rowOf(room: Room25D, ids: string[], tol = 0.15): string[] {
  const objs = (room.objects ?? []).filter((o) => ROW_TYPES.has(o.type)).map((o) => ({ o, c: centroid(o.footprint) }))
  const levels: number[] = []
  for (const { o, c } of objs.filter((x) => ids.includes(x.o.id))) {
    levels.push(c[1])
    const mate = objs
      .filter((x) => x.o.type !== o.type)
      .reduce<{ c: Vec2; d: number } | null>((best, x) => {
        const d = Math.hypot(x.c[0] - c[0], x.c[1] - c[1])
        return !best || d < best.d ? { c: x.c, d } : best
      }, null)
    if (mate && mate.d < 1) levels.push(mate.c[1])
  }
  return objs.filter(({ c }) => levels.some((y) => Math.abs(c[1] - y) <= tol)).map(({ o }) => o.id)
}

/**
 * Duplica la fila (mesas+sillas) de la selección, desplazada en +Y una profundidad de fila
 * (alto del bbox de la fila + 3 cm, redondeado a 5 cm). Si no hay mesas/sillas, duplica la selección.
 */
export function duplicateRow(room: Room25D, ids: string[]): { room: Room25D; ids: string[] } {
  const row = rowOf(room, ids)
  const target = row.length ? row : ids
  const pts = (room.objects ?? []).filter((o) => target.includes(o.id)).flatMap((o) => o.footprint)
  if (!pts.length) return duplicate(room, target, [0.3, -0.3])
  const [, minY, , maxY] = bbox(pts)
  const pitch = round(Math.ceil((maxY - minY + 0.03) / 0.05 - 1e-9) * 0.05)
  return duplicate(room, target, [0, pitch])
}

/** Tamaño (ancho × fondo) y alturas por defecto de cada tipo de objeto. */
export const OBJECT_DEFAULTS: Record<Type, { label: string; color: string; w: number; d: number; z_min: number; z_max: number; blocks: boolean }> = {
  student_desk: { label: 'Mesa alumno', color: '#d6b48a', w: 0.6, d: 0.45, z_min: 0, z_max: 0.75, blocks: true },
  chair: { label: 'Silla', color: '#a1887f', w: 0.4, d: 0.4, z_min: 0, z_max: 0.85, blocks: true },
  teacher_desk: { label: 'Escritorio docente', color: '#8d6e63', w: 1.4, d: 0.7, z_min: 0, z_max: 0.76, blocks: true },
  whiteboard: { label: 'Pizarra', color: '#334155', w: 2.0, d: 0.05, z_min: 0.9, z_max: 2.1, blocks: true },
  wall: { label: 'Muro', color: '#64748b', w: 2.0, d: 0.15, z_min: 0, z_max: 2.8, blocks: true },
  column: { label: 'Columna', color: '#475569', w: 0.3, d: 0.3, z_min: 0, z_max: 3.0, blocks: true },
  door: { label: 'Puerta', color: '#22c55e', w: 0.9, d: 0.05, z_min: 0, z_max: 2.1, blocks: false },
  window: { label: 'Ventana', color: '#38bdf8', w: 1.5, d: 0.05, z_min: 1.0, z_max: 2.2, blocks: false },
  shelf: { label: 'Estante', color: '#b45309', w: 1.0, d: 0.4, z_min: 0, z_max: 1.8, blocks: true },
  other: { label: 'Otro', color: '#94a3b8', w: 0.5, d: 0.5, z_min: 0, z_max: 1.0, blocks: true },
}

export function makeObject(type: Type, [cx, cy]: Vec2, taken: Set<string>): RoomObject {
  const d = OBJECT_DEFAULTS[type]
  const [x0, y0, x1, y1] = [cx - d.w / 2, cy - d.d / 2, cx + d.w / 2, cy + d.d / 2].map(round)
  return {
    id: uniqueId(type, taken),
    type,
    footprint: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]],
    z_min: d.z_min,
    z_max: d.z_max,
    blocks_vision: d.blocks,
    seat_slot: type === 'chair' ? { position: [round(cx), round(cy)], facing_deg: 90 } : null,
    confidence: null,
  }
}

export function makeObserver([x, y]: Vec2, taken: Set<string>): Observer {
  return {
    id: uniqueId('observador', taken),
    position: [round(x), round(y)],
    eye_height: 1.65,
    facing_deg: 90,
    fov_deg: 120,
    max_distance: 15,
    time_weight: 1,
  }
}

/** Ángulo (grados, 0°=+X antihorario) de `from` a `to` en mundo. */
export const angleDeg = ([x0, y0]: Vec2, [x1, y1]: Vec2) => normDeg((Math.atan2(y1 - y0, x1 - x0) * 180) / Math.PI)

export const emptyRoom = (): Room25D => ({
  version: '1.0',
  name: 'Salón nuevo',
  units: 'm',
  boundary: [[0, 0], [8, 0], [8, 6], [0, 6]],
  objects: [],
  people: [],
  observers: [],
  analysis_config: { grid_resolution: 0.1, target_height: 0.75, visible_threshold: 0.5 },
})
