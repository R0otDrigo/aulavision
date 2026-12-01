// Nodos Konva memoizados: solo se re-renderiza lo que cambió (el arrastre no toca React hasta dragend).
import type Konva from 'konva'
import { memo, useRef } from 'react'
import { Circle, Group, Line, Wedge } from 'react-konva'
import type { Observer, Person, RoomObject } from '../api/types'
import { OBJECT_DEFAULTS, PX_PER_M, angleDeg, canvasToWorld, centroid, worldToCanvas, type Vec2 } from './geometry'

const HIGHLIGHT = '#f97316'
const SELECT = '#2563eb'

interface ObjectProps {
  obj: RoomObject
  selected: boolean
  highlighted: boolean
  /** Silla libre resaltada en modo "sentar alumno". */
  seatable: boolean
  draggable: boolean
  /** Alumno sentado en esta silla: su nodo se mueve con ella durante el arrastre. */
  seatedId?: string
  onMoved: (id: string, newCentroidCanvas: Vec2, node: Konva.Node) => void
  onRotated: (id: string, deltaDegWorld: number, node: Konva.Node) => void
}

export const ObjectShape = memo(function ObjectShape(p: ObjectProps) {
  const { obj } = p
  const c = centroid(obj.footprint)
  const [cx, cy] = worldToCanvas(c)
  const points = obj.footprint.flatMap((pt) => {
    const [x, y] = worldToCanvas(pt as Vec2)
    return [x - cx, y - cy]
  })
  const seat = useRef<{ node: Konva.Node; x: number; y: number } | null>(null)
  return (
    <Line
      id={obj.id}
      x={cx}
      y={cy}
      points={points}
      closed
      fill={OBJECT_DEFAULTS[obj.type].color}
      opacity={obj.blocks_vision === false ? 0.6 : 0.95}
      stroke={p.highlighted ? HIGHLIGHT : p.selected ? SELECT : p.seatable ? '#16a34a' : '#1e293b'}
      strokeWidth={p.highlighted || p.selected || p.seatable ? 3 : 1}
      dash={p.seatable ? [4, 3] : undefined}
      strokeScaleEnabled={false}
      draggable={p.draggable}
      onDragStart={(e) => {
        const node = p.seatedId ? e.target.getStage()?.findOne('#' + p.seatedId) : undefined
        seat.current = node ? { node, x: node.x(), y: node.y() } : null
      }}
      onDragMove={(e) => {
        const s = seat.current
        if (s) s.node.position({ x: s.x + e.target.x() - cx, y: s.y + e.target.y() - cy })
      }}
      onDragEnd={(e) => p.onMoved(obj.id, [e.target.x(), e.target.y()], e.target)}
      // Konva rota en sentido horario en pantalla; con Y invertida eso es -deg en el mundo.
      onTransformEnd={(e) => p.onRotated(obj.id, -e.target.rotation(), e.target)}
    />
  )
})

interface PersonProps {
  person: Person
  selected: boolean
  highlighted: boolean
  atRisk: boolean
  onMoved: (id: string, posCanvas: Vec2, node: Konva.Node) => void
}

export const PersonShape = memo(function PersonShape({ person, selected, highlighted, atRisk, onMoved }: PersonProps) {
  const [x, y] = worldToCanvas(person.position as Vec2)
  return (
    <Circle
      id={person.id}
      x={x}
      y={y}
      radius={(person.radius ?? 0.23) * PX_PER_M}
      fill={person.role === 'teacher' ? '#7c3aed' : atRisk ? '#ef4444' : '#3b82f6'}
      stroke={highlighted ? HIGHLIGHT : selected ? SELECT : '#ffffff'}
      strokeWidth={highlighted || selected ? 3 : 1.5}
      strokeScaleEnabled={false}
      // Los sentados van con su silla; los de pie se arrastran libremente.
      draggable={!person.seat_id}
      onDragEnd={(e) => onMoved(person.id, [e.target.x(), e.target.y()], e.target)}
    />
  )
})

interface ObserverProps {
  obs: Observer
  selected: boolean
  /** Radio máximo del cono para dibujar (m): max_distance recortado al tamaño del salón. */
  maxRadius: number
  /** Contorno en lienzo para recortar el cono. */
  clip: number[]
  draggable: boolean
  onChange: (id: string, patch: Partial<Observer>) => void
}

const HANDLE_M = 0.9

export const ObserverShape = memo(function ObserverShape({ obs, selected, maxRadius, clip, draggable, onChange }: ObserverProps) {
  const wedge = useRef<Konva.Wedge>(null)
  const handle = useRef<Konva.Circle>(null)
  const [x, y] = worldToCanvas(obs.position as Vec2)
  const facing = obs.facing_deg ?? 90
  const fov = obs.fov_deg ?? 120
  const radius = Math.min(obs.max_distance ?? 15, maxRadius) * PX_PER_M
  // Wedge: barre en horario desde `rotation`; en mundo (Y arriba) el cono va de facing-fov/2 a facing+fov/2.
  const rot = (f: number) => -(f + fov / 2)
  const handleAt = (cxy: Vec2, f: number): Vec2 => {
    const r = (f * Math.PI) / 180
    return [cxy[0] + Math.cos(r) * HANDLE_M * PX_PER_M, cxy[1] - Math.sin(r) * HANDLE_M * PX_PER_M]
  }
  const [hx, hy] = handleAt([x, y], facing)
  return (
    <>
      <Group listening={false} clipFunc={(ctx) => polyPath(ctx, clip)}>
        <Wedge ref={wedge} x={x} y={y} radius={radius} angle={Math.min(fov, 360)} rotation={rot(facing)} fill="rgba(250,204,21,0.18)" stroke="#ca8a04" strokeWidth={1} strokeScaleEnabled={false} />
      </Group>
      <Line points={[x, y, hx, hy]} stroke="#ca8a04" strokeWidth={1.5} strokeScaleEnabled={false} listening={false} />
      <Circle
        id={obs.id}
        x={x}
        y={y}
        radius={0.18 * PX_PER_M}
        fill="#eab308"
        stroke={selected ? SELECT : '#713f12'}
        strokeWidth={selected ? 3 : 1.5}
        strokeScaleEnabled={false}
        draggable={draggable}
        onDragMove={(e) => {
          wedge.current?.position(e.target.position())
          const [nx, ny] = handleAt([e.target.x(), e.target.y()], facing)
          handle.current?.position({ x: nx, y: ny })
        }}
        onDragEnd={(e) => onChange(obs.id, { position: canvasToWorld([e.target.x(), e.target.y()]) })}
      />
      <Circle
        ref={handle}
        name="handle"
        x={hx}
        y={hy}
        radius={0.09 * PX_PER_M}
        fill="#ffffff"
        stroke="#ca8a04"
        strokeWidth={2}
        strokeScaleEnabled={false}
        draggable={draggable}
        onDragMove={(e) => {
          const f = angleDeg(canvasToWorld([x, y]), canvasToWorld([e.target.x(), e.target.y()]))
          wedge.current?.rotation(rot(f))
          const [nx, ny] = handleAt([x, y], f)
          e.target.position({ x: nx, y: ny })
        }}
        onDragEnd={(e) => {
          const f = angleDeg(canvasToWorld([x, y]), canvasToWorld([e.target.x(), e.target.y()]))
          onChange(obs.id, { facing_deg: Math.round(f) })
        }}
      />
    </>
  )
})

function polyPath(ctx: { beginPath(): void; moveTo(x: number, y: number): void; lineTo(x: number, y: number): void; closePath(): void }, pts: number[]) {
  ctx.beginPath()
  for (let i = 0; i < pts.length; i += 2) (i ? ctx.lineTo : ctx.moveTo).call(ctx, pts[i], pts[i + 1])
  ctx.closePath()
}
