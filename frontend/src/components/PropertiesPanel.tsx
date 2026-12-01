import type { Observer, Person, Room25D, RoomObject } from '../api/types'
import { OBJECT_DEFAULTS, replaceObjects, rotateObject } from '../editor2d/geometry'
import { deleteSelection } from '../editor2d/actions'
import { useStore } from '../store'
import { Btn, Section } from './ui'

const upd = (fn: (r: Room25D) => Room25D) => useStore.getState().updateRoom(fn)

function Num({ label, value, step = 0.05, min, max, onChange }: { label: string; value: number; step?: number; min?: number; max?: number; onChange: (v: number) => void }) {
  return (
    <label className="flex items-center justify-between gap-2 text-sm">
      <span className="text-slate-600">{label}</span>
      <input
        type="number"
        className="w-24 rounded border border-slate-300 px-1 py-0.5 text-right"
        value={value}
        step={step}
        min={min}
        max={max}
        onChange={(e) => {
          const v = e.target.valueAsNumber
          if (Number.isFinite(v)) onChange(v)
        }}
      />
    </label>
  )
}

export function PropertiesPanel() {
  const selection = useStore((s) => s.selection)
  const room = useStore((s) => s.room)
  if (!selection.length) {
    return (
      <Section title="Propiedades">
        <p className="text-sm text-slate-500">Selecciona un elemento (Mayús+clic para varios).</p>
      </Section>
    )
  }
  const id = selection[0]
  const obj = room.objects?.find((o) => o.id === id)
  const person = room.people?.find((p) => p.id === id)
  const obs = room.observers?.find((o) => o.id === id)
  return (
    <Section title={selection.length > 1 ? `${selection.length} seleccionados` : 'Propiedades'}>
      {selection.length === 1 && (
        <div className="grid gap-1.5">
          <p className="truncate font-mono text-sm text-slate-800" title={id}>{id}</p>
          {obj && <ObjectProps obj={obj} />}
          {person && <PersonProps person={person} />}
          {obs && <ObserverProps obs={obs} />}
        </div>
      )}
      <Btn className="mt-2 w-full" onClick={deleteSelection} title="Supr">Borrar</Btn>
    </Section>
  )
}

function ObjectProps({ obj }: { obj: RoomObject }) {
  const set = (patch: Partial<RoomObject>) => upd((r) => replaceObjects(r, [{ ...obj, ...patch }]))
  const rot = (deg: number) => upd((r) => replaceObjects(r, [rotateObject(obj, deg)]))
  return (
    <>
      <p className="text-sm text-slate-600">{OBJECT_DEFAULTS[obj.type].label}</p>
      <Num label="z mín (m)" value={obj.z_min ?? 0} min={0} onChange={(z_min) => z_min < obj.z_max && set({ z_min })} />
      <Num label="z máx (m)" value={obj.z_max} min={0.01} onChange={(z_max) => z_max > (obj.z_min ?? 0) && set({ z_max })} />
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={obj.blocks_vision ?? true} onChange={(e) => set({ blocks_vision: e.target.checked })} />
        Bloquea la visión
      </label>
      <div className="flex gap-1">
        <Btn className="flex-1" onClick={() => rot(90)} aria-label="Rotar 90° antihorario">⟲ 90°</Btn>
        <Btn className="flex-1" onClick={() => rot(-90)} aria-label="Rotar 90° horario">⟳ 90°</Btn>
        <Btn className="flex-1" onClick={() => rot(15)} aria-label="Rotar 15° antihorario">⟲ 15°</Btn>
      </div>
    </>
  )
}

function PersonProps({ person }: { person: Person }) {
  const set = (patch: Partial<Person>) => upd((r) => ({ ...r, people: (r.people ?? []).map((p) => (p.id === person.id ? { ...p, ...patch } : p)) }))
  return (
    <>
      <p className="text-sm text-slate-600">{person.seat_id ? `Sentado en ${person.seat_id}` : 'De pie / sin silla'}</p>
      <label className="flex items-center justify-between text-sm">
        <span className="text-slate-600">Postura</span>
        <select className="rounded border border-slate-300 px-1 py-0.5" value={person.posture ?? 'seated'} onChange={(e) => set({ posture: e.target.value as Person['posture'] })}>
          <option value="seated">sentado</option>
          <option value="standing">de pie</option>
        </select>
      </label>
      <Num label="Altura (m)" value={person.height ?? 1.25} min={0.1} onChange={(height) => height > 0 && set({ height })} />
    </>
  )
}

function ObserverProps({ obs }: { obs: Observer }) {
  const set = (patch: Partial<Observer>) => upd((r) => ({ ...r, observers: (r.observers ?? []).map((o) => (o.id === obs.id ? { ...o, ...patch } : o)) }))
  return (
    <>
      <p className="text-sm text-slate-600">Observador (arrastra la manija blanca para orientar)</p>
      <Num label="Altura ojos (m)" value={obs.eye_height ?? 1.65} min={0.1} onChange={(eye_height) => eye_height > 0 && set({ eye_height })} />
      <Num label="FOV (°)" value={obs.fov_deg ?? 120} step={5} min={1} max={360} onChange={(fov_deg) => fov_deg > 0 && fov_deg <= 360 && set({ fov_deg })} />
      <Num label="Orientación (°)" value={obs.facing_deg ?? 90} step={5} onChange={(facing_deg) => set({ facing_deg })} />
      <Num label="Distancia máx. (m)" value={obs.max_distance ?? 15} step={0.5} min={0.1} onChange={(max_distance) => max_distance > 0 && set({ max_distance })} />
      <Num label="Peso temporal" value={obs.time_weight ?? 1} step={0.1} min={0} onChange={(time_weight) => time_weight >= 0 && set({ time_weight })} />
    </>
  )
}
