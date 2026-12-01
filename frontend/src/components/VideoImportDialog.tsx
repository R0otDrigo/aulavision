// "Desde video (asistido)": para quien no tiene escáner 3D. El video se reproduce y se
// muestrea SOLO en el navegador (no se sube); el usuario cuenta filas/columnas y estima medidas,
// y el backend genera el Room25D (/layout) para corregirlo luego en el editor.
import { useEffect, useState, type ReactNode } from 'react'
import * as api from '../api/client'
import type { LayoutParams } from '../api/types'
import { useStore } from '../store'
import { Btn } from './ui'

const FRAMES = 8

/** Extrae `n` fotogramas repartidos en el video como data URLs (miniaturas de 200 px). */
async function extractFrames(url: string, n: number): Promise<string[]> {
  const video = document.createElement('video')
  video.muted = true
  video.preload = 'auto'
  video.src = url
  await new Promise((ok, fail) => {
    video.onloadedmetadata = ok
    video.onerror = () => fail(new Error('el navegador no puede leer este video'))
  })
  const canvas = document.createElement('canvas')
  canvas.width = 200
  canvas.height = Math.round((200 * video.videoHeight) / video.videoWidth) || 200
  const ctx = canvas.getContext('2d')!
  const frames: string[] = []
  for (let i = 0; i < n; i++) {
    video.currentTime = (video.duration * (i + 0.5)) / n
    await new Promise((ok) => (video.onseeked = ok))
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
    frames.push(canvas.toDataURL('image/jpeg', 0.7))
  }
  video.removeAttribute('src')
  return frames
}

const DEFAULTS: Required<Omit<LayoutParams, 'desk_depth' | 'fill_students'>> = {
  name: 'Salón desde video',
  width: 7,
  length: 8,
  rows: 5,
  columns: 3,
  seats_per_desk: 2,
  row_pitch: 1,
  front_gap: 1.8,
  teacher_desk: 'left',
  door: 'front_right',
}

export function VideoImportDialog({ onClose }: { onClose: () => void }) {
  const [videoUrl, setVideoUrl] = useState<string | null>(null)
  const [frames, setFrames] = useState<string[]>([])
  const [p, setP] = useState(DEFAULTS)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => () => void (videoUrl && URL.revokeObjectURL(videoUrl)), [videoUrl])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const pickVideo = (file: File | undefined) => {
    if (!file) return
    const url = URL.createObjectURL(file)
    setVideoUrl(url)
    setFrames([])
    setError(null)
    extractFrames(url, FRAMES).then(setFrames, (e: Error) => setError(e.message))
  }

  const set = <K extends keyof typeof p>(k: K, v: (typeof p)[K]) => setP((old) => ({ ...old, [k]: v }))
  const num = (k: 'width' | 'length' | 'rows' | 'columns' | 'row_pitch' | 'front_gap', label: string, step: number) => (
    <Field label={label}>
      <input
        type="number"
        step={step}
        min={0}
        className="w-full rounded border border-slate-300 px-2 py-1"
        value={p[k]}
        onChange={(e) => set(k, Number(e.target.value))}
      />
    </Field>
  )

  const generate = async () => {
    setBusy(true)
    setError(null)
    try {
      const room = await api.generateLayout(p)
      useStore.getState().setRoom(room, { reset: true })
      useStore.getState().notify({
        kind: 'info',
        text: 'Salón generado desde el video: ajusta pizarra, puerta y objetos que no encajen.',
      })
      onClose()
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4" onClick={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="video-dialog-title"
        className="flex max-h-full w-full max-w-5xl flex-col gap-3 overflow-auto rounded-lg bg-white p-4 shadow-xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between">
          <h2 id="video-dialog-title" className="text-lg font-semibold">Salón desde video (asistido)</h2>
          <Btn onClick={onClose} aria-label="Cerrar">✕</Btn>
        </div>
        <p className="text-sm text-slate-600">
          Sin escáner 3D: graba un recorrido del salón vacío, míralo aquí y cuenta las filas y columnas de mesas.
          El video no sale de tu navegador. Las medidas son estimadas: corrígelas después en el editor.
        </p>
        <label className="text-sm">
          <span className="mr-2 font-medium">Video del salón</span>
          <input type="file" accept="video/*" onChange={(e) => pickVideo(e.target.files?.[0])} />
        </label>

        <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_18rem]">
          <div className="flex flex-col gap-2">
            {videoUrl ? (
              <video src={videoUrl} controls className="max-h-[50vh] w-full rounded bg-black" />
            ) : (
              <div className="flex h-48 items-center justify-center rounded border border-dashed border-slate-300 text-sm text-slate-500">
                Elige un video (mp4, mov, webm…)
              </div>
            )}
            {frames.length > 0 && (
              <ul className="flex gap-1 overflow-x-auto" aria-label="Fotogramas de referencia">
                {frames.map((src, i) => (
                  <li key={i} className="shrink-0">
                    <img src={src} alt={`Fotograma ${i + 1} de ${frames.length}`} className="h-28 rounded" />
                  </li>
                ))}
              </ul>
            )}
          </div>

          <form
            className="grid grid-cols-2 gap-2 text-sm"
            onSubmit={(e) => {
              e.preventDefault()
              void generate()
            }}
          >
            <Field label="Nombre" wide>
              <input className="w-full rounded border border-slate-300 px-2 py-1" value={p.name} onChange={(e) => set('name', e.target.value)} />
            </Field>
            {num('width', 'Ancho, pared de la pizarra (m)', 0.1)}
            {num('length', 'Largo, frente → fondo (m)', 0.1)}
            {num('rows', 'Filas de mesas', 1)}
            {num('columns', 'Columnas de mesas', 1)}
            <Field label="Puestos por mesa">
              <select className="w-full rounded border border-slate-300 px-1 py-1" value={p.seats_per_desk} onChange={(e) => set('seats_per_desk', Number(e.target.value) as 1 | 2)}>
                <option value={1}>1 (individual)</option>
                <option value={2}>2 (doble)</option>
              </select>
            </Field>
            {num('row_pitch', 'Distancia entre filas (m)', 0.05)}
            {num('front_gap', 'Pizarra → 1ª fila (m)', 0.1)}
            <Field label="Pupitre del profesor">
              <select className="w-full rounded border border-slate-300 px-1 py-1" value={p.teacher_desk} onChange={(e) => set('teacher_desk', e.target.value as LayoutParams['teacher_desk'] & string)}>
                <option value="left">Adelante izquierda</option>
                <option value="center">Adelante centro</option>
                <option value="right">Adelante derecha</option>
                <option value="none">Sin pupitre</option>
              </select>
            </Field>
            <Field label="Puerta" wide>
              <select className="w-full rounded border border-slate-300 px-1 py-1" value={p.door} onChange={(e) => set('door', e.target.value as LayoutParams['door'] & string)}>
                <option value="front_left">Adelante izquierda</option>
                <option value="front_right">Adelante derecha</option>
                <option value="back_left">Atrás izquierda</option>
                <option value="back_right">Atrás derecha</option>
                <option value="none">No indicar</option>
              </select>
            </Field>
            <p className="col-span-2 text-xs text-slate-500">
              Izquierda/derecha mirando hacia la pizarra. Referencia: una mesa doble mide ~1,2 m; una baldosa suele medir 0,3–0,6 m.
            </p>
            {error && (
              <p role="alert" className="col-span-2 rounded bg-red-50 p-2 text-red-700">{error}</p>
            )}
            <div className="col-span-2 flex justify-end gap-2">
              <Btn onClick={onClose}>Cancelar</Btn>
              <button type="submit" disabled={busy} className="rounded border border-blue-600 bg-blue-600 px-3 py-1 text-white hover:bg-blue-700 disabled:opacity-50">
                {busy ? 'Generando…' : 'Generar salón'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}

function Field({ label, wide, children }: { label: string; wide?: boolean; children: ReactNode }) {
  return (
    <label className={`flex flex-col gap-0.5 ${wide ? 'col-span-2' : ''}`}>
      <span className="text-xs text-slate-600">{label}</span>
      {children}
    </label>
  )
}
