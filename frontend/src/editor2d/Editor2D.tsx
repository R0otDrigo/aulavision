import type Konva from 'konva'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Circle, Layer, Line, Stage, Transformer } from 'react-konva'
import type { Observer, RoomObject } from '../api/types'
import { cellAt } from '../heatmap/colormap'
import { HeatmapLayer } from '../heatmap/HeatmapLayer'
import { useStore } from '../store'
import {
  PX_PER_M,
  bbox,
  canvasToWorld,
  centroid,
  fitView,
  placeStudent,
  replaceObjects,
  rotateObject,
  round,
  snap,
  translateObject,
  worldToCanvas,
  zoomAt,
  type Vec2,
  type View,
} from './geometry'
import { useEditorKeys } from './keys'
import { ObjectShape, ObserverShape, PersonShape } from './shapes'

/** Id del elemento del salón bajo el clic (los nodos llevan el id del objeto/persona/observador). */
const itemIdOf = (t: Konva.Node): string | null => (t.getType() === 'Stage' || t.name() === 'handle' ? null : t.id() || null)

export function Editor2D() {
  const room = useStore((s) => s.room)
  const selection = useStore((s) => s.selection)
  const highlightId = useStore((s) => s.highlightId)
  const tool = useStore((s) => s.tool)
  const snapStep = useStore((s) => s.snapStep)
  const showHeatmap = useStore((s) => s.showHeatmap)
  const analysis = useStore((s) => s.analysis)

  const wrap = useRef<HTMLDivElement>(null)
  const stageRef = useRef<Konva.Stage>(null)
  const trRef = useRef<Konva.Transformer>(null)
  const tipRef = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ w: 0, h: 0 })
  const [view, setView] = useState<View>({ scale: 1, x: 0, y: 0 })
  const [draft, setDraft] = useState<Vec2[]>([])
  const [cursor, setCursor] = useState<Vec2 | null>(null)

  useEffect(() => {
    const el = wrap.current
    if (!el) return
    const ro = new ResizeObserver(([e]) => setSize({ w: e.contentRect.width, h: e.contentRect.height }))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // Encuadra al cargar un salón o cambiar el contorno (no en cada resize).
  const fit = () => setView(fitView(room.boundary as Vec2[], size.w, size.h))
  const [fittedFor, setFittedFor] = useState<unknown>(null)
  if (size.w > 0 && fittedFor !== room.boundary) {
    setFittedFor(room.boundary)
    fit()
  }

  // Transformer: solo rota, y solo con un único objeto seleccionado.
  useEffect(() => {
    const tr = trRef.current
    const stage = stageRef.current
    if (!tr || !stage) return
    const objIds = new Set((room.objects ?? []).map((o) => o.id))
    const node = selection.length === 1 && objIds.has(selection[0]) && tool === 'select' ? stage.findOne('#' + selection[0]) : undefined
    tr.nodes(node ? [node] : [])
  }, [selection, room.objects, tool])

  const snapV = useCallback((p: Vec2): Vec2 => [snap(p[0], snapStep), snap(p[1], snapStep)], [snapStep])

  const finishPolygon = () => {
    if (draft.length >= 3) {
      const s = useStore.getState()
      s.updateRoom((r) => ({ ...r, boundary: draft as typeof r.boundary }))
      s.setTool('select')
    }
    setDraft([])
  }
  // Al cambiar de herramienta se descarta el contorno a medio dibujar.
  const [draftTool, setDraftTool] = useState(tool)
  if (draftTool !== tool) {
    setDraftTool(tool)
    setDraft([])
  }

  useEditorKeys({ polygonActive: draft.length > 0, finishPolygon, cancelPolygon: () => setDraft([]) })

  // Callbacks estables para los nodos memoizados (leen el estado al momento).
  const onObjectMoved = useCallback(
    (id: string, cxy: Vec2, node: Konva.Node) => {
      const s = useStore.getState()
      const o = s.room.objects?.find((x) => x.id === id)
      if (!o) return
      const c = centroid(o.footprint)
      const target = snapV(canvasToWorld(cxy))
      const moved = translateObject(o, [round(target[0] - c[0]), round(target[1] - c[1])])
      // Fija el nodo en la posición final aunque el snap deje los props iguales.
      const [nx, ny] = worldToCanvas(centroid(moved.footprint))
      node.position({ x: nx, y: ny })
      s.updateRoom((r) => replaceObjects(r, [moved]))
    },
    [snapV],
  )
  const onObjectRotated = useCallback((id: string, deg: number, node: Konva.Node) => {
    node.rotation(0)
    const s = useStore.getState()
    const o = s.room.objects?.find((x) => x.id === id)
    if (o && Math.abs(deg) > 0.01) s.updateRoom((r) => replaceObjects(r, [rotateObject(o, deg)]))
  }, [])
  const onPersonMoved = useCallback((id: string, xy: Vec2) => {
    const [x, y] = canvasToWorld(xy)
    useStore.getState().updateRoom((r) => ({
      ...r,
      people: (r.people ?? []).map((p) => (p.id === id ? { ...p, position: [round(x), round(y)] } : p)),
    }))
  }, [])
  const onObserverChange = useCallback((id: string, patch: Partial<Observer>) => {
    if (patch.position) patch.position = [round(patch.position[0]), round(patch.position[1])]
    useStore.getState().updateRoom((r) => ({
      ...r,
      observers: (r.observers ?? []).map((o) => (o.id === id ? { ...o, ...patch } : o)),
    }))
  }, [])

  const pointerWorld = (): Vec2 | null => {
    const p = stageRef.current?.getRelativePointerPosition()
    return p ? canvasToWorld([p.x, p.y]) : null
  }

  const onStageClick = (e: Konva.KonvaEventObject<MouseEvent>) => {
    const s = useStore.getState()
    const id = itemIdOf(e.target)
    if (tool === 'polygon') {
      const w = pointerWorld()
      if (!w) return
      const p = snapV(w)
      const [first, last] = [draft[0], draft[draft.length - 1]]
      if (draft.length >= 3 && Math.hypot(p[0] - first[0], p[1] - first[1]) < 0.15) finishPolygon()
      // El doble clic final genera clics repetidos en el mismo punto: se ignoran.
      else if (!last || last[0] !== p[0] || last[1] !== p[1]) setDraft([...draft, p])
      return
    }
    if (tool === 'seat') {
      if (id) s.updateRoom((r) => placeStudent(r, id))
      return
    }
    if (!id) s.select([])
    else if (e.evt.shiftKey) s.select(s.selection.includes(id) ? s.selection.filter((x) => x !== id) : [...s.selection, id])
    else s.select([id])
  }

  const onMouseMove = () => {
    const w = pointerWorld()
    if (tool === 'polygon') setCursor(w)
    const tip = tipRef.current
    if (!tip) return
    const cell = w && showHeatmap && analysis ? cellAt(analysis.visibility_grid, w) : undefined
    if (!w || !cell || cell.value === null) {
      tip.style.display = 'none'
      return
    }
    const pos = stageRef.current?.getPointerPosition()
    tip.style.display = 'block'
    tip.style.transform = `translate(${(pos?.x ?? 0) + 14}px, ${(pos?.y ?? 0) + 14}px)`
    tip.textContent = `x ${w[0].toFixed(2)} m · y ${w[1].toFixed(2)} m · visibilidad ${Math.round(cell.value * 100)} %`
  }

  const onWheel = (e: Konva.KonvaEventObject<WheelEvent>) => {
    e.evt.preventDefault()
    const p = stageRef.current?.getPointerPosition()
    if (p) setView((v) => zoomAt(v, [p.x, p.y], e.evt.deltaY < 0 ? 1.1 : 1 / 1.1))
  }

  // Derivados memoizados.
  const objects = room.objects ?? NONE
  const people = room.people ?? NONE
  const observers = room.observers ?? NONE
  const sel = useMemo(() => new Set(selection), [selection])
  const seatedBy = useMemo(() => new Map(people.filter((p) => p.seat_id).map((p) => [p.seat_id as string, p.id])), [people])
  const atRisk = useMemo(() => {
    const th = room.analysis_config?.visible_threshold ?? 0.5
    return new Set((analysis?.per_student ?? []).filter((s) => s.visible_fraction < th).map((s) => s.person_id))
  }, [analysis, room.analysis_config])
  const boundaryPts = useMemo(() => room.boundary.flatMap((p) => worldToCanvas(p as Vec2)), [room.boundary])
  const roomDiag = useMemo(() => {
    const [x0, y0, x1, y1] = bbox(room.boundary as Vec2[])
    return Math.hypot(x1 - x0, y1 - y0)
  }, [room.boundary])
  const gridLines = useMemo(() => {
    const [x0, y0, x1, y1] = bbox(room.boundary as Vec2[]).map((v, i) => (i < 2 ? Math.floor(v) - 1 : Math.ceil(v) + 1))
    const lines: { pts: number[]; major: boolean }[] = []
    for (let x = x0; x <= x1; x += 0.5) lines.push({ pts: [...worldToCanvas([x, y0]), ...worldToCanvas([x, y1])], major: x % 1 === 0 })
    for (let y = y0; y <= y1; y += 0.5) lines.push({ pts: [...worldToCanvas([x0, y]), ...worldToCanvas([x1, y])], major: y % 1 === 0 })
    return lines
  }, [room.boundary])

  const editable = tool === 'select'
  // Orden de dibujo: pizarras/muros/puertas debajo, luego mesas y sillas.
  const ordered = useMemo(() => [...objects].sort((a, b) => zOrder(a) - zOrder(b)), [objects])

  return (
    <div ref={wrap} className="relative h-full w-full overflow-hidden bg-slate-100" onMouseLeave={() => tipRef.current && (tipRef.current.style.display = 'none')}>
      {size.w > 0 && (
        <Stage
          ref={stageRef}
          width={size.w}
          height={size.h}
          scaleX={view.scale}
          scaleY={view.scale}
          x={view.x}
          y={view.y}
          draggable
          onDragEnd={(e) => {
            if (e.target === e.target.getStage()) setView((v) => ({ ...v, x: e.target.x(), y: e.target.y() }))
          }}
          onWheel={onWheel}
          onClick={onStageClick}
          onDblClick={() => tool === 'polygon' && finishPolygon()}
          onMouseMove={onMouseMove}
          style={{ cursor: tool === 'select' ? 'default' : 'crosshair' }}
        >
          <Layer listening={false}>
            {gridLines.map((l, i) => (
              <Line key={i} points={l.pts} stroke={l.major ? '#cbd5e1' : '#e2e8f0'} strokeWidth={1} strokeScaleEnabled={false} />
            ))}
            <Line points={boundaryPts} closed fill="#ffffff" stroke="#0f172a" strokeWidth={3} strokeScaleEnabled={false} />
          </Layer>
          {showHeatmap && analysis && (
            <Layer listening={false}>
              <HeatmapLayer grid={analysis.visibility_grid} zones={analysis.blind_zones} />
            </Layer>
          )}
          <Layer>
            {ordered.map((o) => (
              <ObjectShape
                key={o.id}
                obj={o}
                selected={sel.has(o.id)}
                highlighted={highlightId === o.id}
                seatable={tool === 'seat' && o.type === 'chair' && !seatedBy.has(o.id)}
                draggable={editable}
                seatedId={seatedBy.get(o.id)}
                onMoved={onObjectMoved}
                onRotated={onObjectRotated}
              />
            ))}
            {people.map((p) => (
              <PersonShape key={p.id} person={p} selected={sel.has(p.id)} highlighted={highlightId === p.id} atRisk={atRisk.has(p.id)} onMoved={onPersonMoved} />
            ))}
            {observers.map((o) => (
              <ObserverShape key={o.id} obs={o} selected={sel.has(o.id)} maxRadius={roomDiag} clip={boundaryPts} draggable={editable} onChange={onObserverChange} />
            ))}
            <Transformer ref={trRef} resizeEnabled={false} rotateEnabled rotationSnaps={[0, 45, 90, 135, 180, 225, 270, 315]} rotationSnapTolerance={6} borderStroke="#2563eb" anchorStroke="#2563eb" />
            {tool === 'polygon' && draft.length > 0 && (
              <>
                <Line
                  points={[...draft, ...(cursor ? [snapV(cursor)] : [])].flatMap((p) => worldToCanvas(p))}
                  stroke="#2563eb"
                  strokeWidth={2}
                  dash={[6, 4]}
                  strokeScaleEnabled={false}
                  listening={false}
                />
                {draft.map((p, i) => {
                  const [x, y] = worldToCanvas(p)
                  return <Circle key={i} x={x} y={y} radius={(i === 0 ? 0.12 : 0.07) * PX_PER_M} fill={i === 0 ? '#2563eb' : '#93c5fd'} listening={false} />
                })}
              </>
            )}
          </Layer>
        </Stage>
      )}
      <div ref={tipRef} role="tooltip" className="pointer-events-none absolute left-0 top-0 hidden rounded bg-slate-900/90 px-2 py-1 text-xs text-white shadow" />
      <div className="absolute bottom-2 left-2 flex items-center gap-2 rounded bg-white/90 px-2 py-1 text-xs text-slate-700 shadow">
        <span>Escala: {Math.round(view.scale * PX_PER_M)} px/m</span>
        <button type="button" className="rounded border border-slate-300 px-2 py-0.5 hover:bg-slate-100" onClick={fit}>
          Encuadrar
        </button>
      </div>
      {tool !== 'select' && (
        <div className="absolute left-1/2 top-2 -translate-x-1/2 rounded bg-blue-600 px-3 py-1 text-xs text-white shadow">
          {tool === 'polygon'
            ? 'Clic para añadir vértices · doble clic, Enter o clic en el primer vértice para cerrar · Esc cancela'
            : 'Clic en una silla libre (borde verde) para sentar un alumno · Esc para salir'}
        </div>
      )}
    </div>
  )
}

const NONE: never[] = []
const Z_ORDER: Partial<Record<RoomObject['type'], number>> = { wall: 0, window: 0, door: 0, whiteboard: 1, chair: 3, student_desk: 4 }
const zOrder = (o: RoomObject) => Z_ORDER[o.type] ?? 2
