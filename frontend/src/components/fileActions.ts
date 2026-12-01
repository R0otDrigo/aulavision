// Acciones de archivo/backend: cada una avisa del error en la UI en vez de romperla.
import * as api from '../api/client'
import type { Room25D } from '../api/types'
import { emptyRoom } from '../editor2d/geometry'
import { useStore } from '../store'

const st = () => useStore.getState()

async function guard<T>(what: string, fn: () => Promise<T>): Promise<T | undefined> {
  try {
    return await fn()
  } catch (e) {
    st().notify({ kind: 'error', text: `${what}: ${e instanceof Error ? e.message : String(e)}` })
    return undefined
  }
}
const info = (text: string) => st().notify({ kind: 'info', text })

export const loadSample = (name: string) =>
  guard('No se pudo cargar el ejemplo', async () => st().setRoom(await api.getSample(name), { reset: true }))

export const newRoom = () => st().setRoom(emptyRoom(), { reset: true })

export const openRoom = (id: string) =>
  guard('No se pudo abrir el salón', async () => st().setRoom(await api.getRoom(id), { reset: true, roomId: id }))

export const saveRoom = () =>
  guard('No se pudo guardar', async () => {
    const { room, roomId } = st()
    if (roomId) await api.updateRoom(roomId, room)
    else st().setRoomId((await api.createRoom(room)).id)
    info(`Guardado como «${st().roomId}»`)
  })

export const autoSeatAll = () =>
  guard('No se pudo sentar a todos', async () => {
    const room = await api.autoSeat(st().room)
    st().updateRoom(() => room)
  })

export function exportJson() {
  const { room } = st()
  const url = URL.createObjectURL(new Blob([JSON.stringify(room, null, 2)], { type: 'application/json' }))
  const a = document.createElement('a')
  a.href = url
  a.download = `${room.name.replace(/[^\w-]+/g, '_') || 'salon'}.json`
  a.click()
  URL.revokeObjectURL(url)
}

/** JSON local: validación mínima de forma; el backend valida el resto al analizar/guardar. */
export const importJsonFile = (file: File) =>
  guard('JSON inválido', async () => {
    const room = JSON.parse(await file.text()) as Room25D
    if (!room || typeof room.name !== 'string' || !Array.isArray(room.boundary) || room.boundary.length < 3) {
      throw new Error('no parece un Room25D (faltan name/boundary)')
    }
    st().setRoom(room, { reset: true })
  })

export const importScanFile = (file: File) =>
  guard('No se pudo importar el escaneo', async () => {
    st().setRoom(await api.importScan(file), { reset: true })
    info('Escaneo importado: revisa y corrige los objetos detectados.')
  })

export const optimize = () =>
  guard('No se pudo optimizar', async () => {
    const { baseline, variants } = await api.optimizeRoom(st().room)
    const best = variants[0]
    if (best) {
      st().updateRoom(() => best.room)
      const pct = (f: number) => `${(f * 100).toFixed(1)} %`
      info(
        `Mejor variante aplicada (Ctrl+Z para deshacer): ${best.description}. Zona ciega ` +
          `${pct(baseline.unsupervised_fraction)} → ${pct(best.summary.unsupervised_fraction)}.`,
      )
    } else info('No se encontró ninguna variante que reduzca la zona ciega.')
  })

/** Abre el reporte HTML del salón actual en otra pestaña. */
export function openReport() {
  // La pestaña se abre en el clic (síncrono) para que el bloqueador de popups no la frene.
  const tab = window.open('', '_blank')
  return guard('No se pudo abrir el reporte', async () => {
    if (!tab) throw new Error('el navegador bloqueó la pestaña nueva')
    tab.document.title = 'Generando reporte…'
    tab.location.href = URL.createObjectURL(await api.reportHtml(st().room))
    return true
  }).then((ok) => {
    if (!ok) tab?.close()
  })
}
