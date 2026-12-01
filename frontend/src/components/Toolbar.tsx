import { useEffect, useRef, useState, type ChangeEvent } from 'react'
import * as api from '../api/client'
import { useStore } from '../store'
import { exportJson, importJsonFile, importScanFile, loadSample, newRoom, openReport, openRoom, optimize, saveRoom } from './fileActions'
import { Btn } from './ui'
import { VideoImportDialog } from './VideoImportDialog'

export function Toolbar() {
  const name = useStore((s) => s.room.name)
  const roomId = useStore((s) => s.roomId)
  const viewMode = useStore((s) => s.viewMode)
  const setViewMode = useStore((s) => s.setViewMode)
  const canUndo = useStore((s) => s.history.past.length > 0)
  const canRedo = useStore((s) => s.history.future.length > 0)
  const [samples, setSamples] = useState<string[]>([])
  const [rooms, setRooms] = useState<Record<string, string>[]>([])
  const jsonInput = useRef<HTMLInputElement>(null)
  const scanInput = useRef<HTMLInputElement>(null)
  const [videoOpen, setVideoOpen] = useState(false)

  useEffect(() => {
    api.listSamples().then(setSamples, () => setSamples([]))
  }, [])

  const refreshRooms = () => api.listRooms().then(setRooms, () => setRooms([]))

  return (
    <header className="flex flex-wrap items-center gap-2 border-b border-slate-200 bg-white px-3 py-2">
      <h1 className="mr-2 text-lg font-semibold text-slate-900">AulaVision</h1>
      <input
        aria-label="Nombre del salón"
        className="w-44 rounded border border-slate-300 px-2 py-1 text-sm"
        value={name}
        onChange={(e) => useStore.getState().updateRoom((r) => ({ ...r, name: e.target.value }))}
      />
      <Btn onClick={newRoom}>Nuevo</Btn>
      <select
        aria-label="Cargar ejemplo"
        className="rounded border border-slate-300 px-1 py-1 text-sm"
        value=""
        onChange={(e) => e.target.value && loadSample(e.target.value)}
      >
        <option value="">Cargar ejemplo…</option>
        {samples.map((s) => (
          <option key={s} value={s}>{s}</option>
        ))}
      </select>
      <select
        aria-label="Abrir salón guardado"
        className="rounded border border-slate-300 px-1 py-1 text-sm"
        value=""
        onFocus={refreshRooms}
        onMouseDown={refreshRooms}
        onChange={(e) => e.target.value && openRoom(e.target.value)}
      >
        <option value="">Abrir guardado…</option>
        {rooms.map((r) => (
          <option key={r.id} value={r.id}>{r.name ? `${r.name} (${r.id})` : r.id}</option>
        ))}
      </select>
      <Btn onClick={saveRoom} title={roomId ? `Guardar en ${roomId}` : 'Guardar como nuevo'}>Guardar</Btn>
      <Btn onClick={exportJson}>Exportar JSON</Btn>
      <Btn onClick={() => jsonInput.current?.click()}>Importar JSON</Btn>
      <Btn onClick={() => scanInput.current?.click()}>Importar escaneo</Btn>
      <Btn onClick={() => setVideoOpen(true)} title="Sin escáner: arma el salón mirando un video">Desde video</Btn>
      {videoOpen && <VideoImportDialog onClose={() => setVideoOpen(false)} />}
      <input ref={jsonInput} type="file" accept=".json,application/json" hidden onChange={(e) => pick(e, importJsonFile)} />
      <input ref={scanInput} type="file" hidden onChange={(e) => pick(e, importScanFile)} />
      <span className="mx-1 h-6 w-px bg-slate-200" aria-hidden />
      <Btn onClick={() => useStore.getState().undo()} disabled={!canUndo} title="Ctrl+Z">Deshacer</Btn>
      <Btn onClick={() => useStore.getState().redo()} disabled={!canRedo} title="Ctrl+Y">Rehacer</Btn>
      <Btn onClick={optimize}>Optimizar</Btn>
      <Btn onClick={openReport} title="Abrir reporte en otra pestaña">Reporte</Btn>
      <div role="group" aria-label="Vista" className="ml-auto flex">
        <Btn active={viewMode === '2d'} className="rounded-r-none" onClick={() => setViewMode('2d')}>2D</Btn>
        <Btn active={viewMode === '3d'} className="rounded-l-none" onClick={() => setViewMode('3d')}>3D</Btn>
      </div>
    </header>
  )
}

function pick(e: ChangeEvent<HTMLInputElement>, fn: (f: File) => unknown) {
  const f = e.target.files?.[0]
  e.target.value = '' // permite volver a elegir el mismo archivo
  if (f) fn(f)
}
