import type { Type } from '../api/types'
import { addObject, addObserver, duplicateRowSelection, duplicateSelection, selectRow } from '../editor2d/actions'
import { OBJECT_DEFAULTS } from '../editor2d/geometry'
import { useStore } from '../store'
import { autoSeatAll } from './fileActions'
import { Btn, Section } from './ui'

const TYPES = Object.keys(OBJECT_DEFAULTS) as Type[]

export function Palette() {
  const tool = useStore((s) => s.tool)
  const setTool = useStore((s) => s.setTool)
  const snapStep = useStore((s) => s.snapStep)
  const setSnapStep = useStore((s) => s.setSnapStep)
  const showHeatmap = useStore((s) => s.showHeatmap)
  const toggleHeatmap = useStore((s) => s.toggleHeatmap)
  const hasSel = useStore((s) => s.selection.length > 0)

  return (
    <aside aria-label="Paleta" className="w-52 shrink-0 overflow-y-auto border-r border-slate-200 bg-white">
      <Section title="Herramienta">
        <div className="grid gap-1">
          <Btn active={tool === 'select'} onClick={() => setTool('select')}>Seleccionar / mover</Btn>
          <Btn active={tool === 'polygon'} onClick={() => setTool('polygon')}>Dibujar contorno</Btn>
          <Btn active={tool === 'seat'} onClick={() => setTool('seat')}>Sentar alumno</Btn>
        </div>
      </Section>
      <Section title="Añadir">
        <div className="grid gap-1">
          {TYPES.map((t) => (
            <Btn key={t} className="flex items-center gap-2 text-left" onClick={() => addObject(t)} aria-label={`Añadir ${OBJECT_DEFAULTS[t].label}`}>
              <span aria-hidden className="inline-block h-3 w-3 rounded-sm border border-slate-500" style={{ background: OBJECT_DEFAULTS[t].color }} />
              {OBJECT_DEFAULTS[t].label}
            </Btn>
          ))}
          <Btn className="flex items-center gap-2 text-left" onClick={addObserver}>
            <span aria-hidden className="inline-block h-3 w-3 rounded-full border border-yellow-900 bg-yellow-400" />
            Observador
          </Btn>
        </div>
      </Section>
      <Section title="Selección">
        <div className="grid gap-1">
          <Btn disabled={!hasSel} onClick={duplicateSelection} title="Ctrl+D">Duplicar</Btn>
          <Btn disabled={!hasSel} onClick={selectRow}>Seleccionar fila</Btn>
          <Btn disabled={!hasSel} onClick={duplicateRowSelection} title="Copia la fila de mesas y sillas una fila más atrás">Duplicar fila</Btn>
          <Btn onClick={autoSeatAll}>Sentar a todos</Btn>
        </div>
      </Section>
      <Section title="Vista">
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={showHeatmap} onChange={toggleHeatmap} />
          Mapa de calor
        </label>
        <label className="mt-2 flex items-center gap-2 text-sm">
          Snap
          <select className="rounded border border-slate-300 px-1 py-0.5" value={snapStep} onChange={(e) => setSnapStep(Number(e.target.value))}>
            <option value={0}>sin snap</option>
            <option value={0.05}>0.05 m</option>
            <option value={0.1}>0.10 m</option>
          </select>
        </label>
        <p className="mt-2 text-xs leading-snug text-slate-500">
          Rueda: zoom · arrastrar fondo: desplazar · Supr: borrar · Ctrl+Z/Y: deshacer/rehacer · flechas: mover
        </p>
      </Section>
    </aside>
  )
}
