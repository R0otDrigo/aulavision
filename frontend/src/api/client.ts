// Cliente del backend. Vite reenvía /api/* al backend (ver vite.config.ts).
import type { AnalysisResult, LayoutParams, OptimizeResult, Room25D } from './types'

const BASE = '/api'

/** Error HTTP con el detalle que devuelve FastAPI cuando lo hay. */
export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, init)
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail =
        typeof body.detail === 'string'
          ? body.detail
          : Array.isArray(body.detail) // errores 422 de validación: solo los mensajes
            ? body.detail.map((d: { msg?: string }) => d.msg ?? JSON.stringify(d)).join('; ')
            : JSON.stringify(body.detail ?? body)
    } catch {
      /* cuerpo no JSON: nos quedamos con statusText */
    }
    // Ruta inexistente en FastAPI: el endpoint aún no está implementado.
    const hint = /^(Not Found|Method Not Allowed)$/.test(detail) ? ' (endpoint aún no disponible en el backend)' : ''
    throw new ApiError(res.status, `HTTP ${res.status}: ${detail || 'error'}${hint}`)
  }
  return res.json() as Promise<T>
}

const json = (method: string, body: unknown, signal?: AbortSignal): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
  signal,
})

export const getHealth = () => request<{ status: string }>('/health')
export const listSamples = () => request<string[]>('/samples')
export const getSample = (name: string) => request<Room25D>(`/samples/${encodeURIComponent(name)}`)
export const listRooms = () => request<Record<string, string>[]>('/rooms')
export const getRoom = (id: string) => request<Room25D>(`/rooms/${encodeURIComponent(id)}`)
export const createRoom = (room: Room25D) => request<{ id: string }>('/rooms', json('POST', room))
export const updateRoom = (id: string, room: Room25D) => request<Room25D>(`/rooms/${encodeURIComponent(id)}`, json('PUT', room))
export const analyzeRoom = (room: Room25D, signal?: AbortSignal) => request<AnalysisResult>('/analyze', json('POST', room, signal))
export const autoSeat = (room: Room25D) => request<Room25D>('/auto-seat', json('POST', room))

/** Sube un escaneo (multipart `file`) y devuelve el Room25D reconstruido. */
export function importScan(file: File): Promise<Room25D> {
  const form = new FormData()
  form.append('file', file)
  return request<Room25D>('/import', { method: 'POST', body: form })
}

/** Salón generado por filas × columnas (modo "Desde video"). */
export const generateLayout = (p: LayoutParams) => request<Room25D>('/layout', json('POST', p))

export const optimizeRoom = (room: Room25D) => request<OptimizeResult>('/optimize', json('POST', room))

/** Reporte HTML del salón tal como está en pantalla (no hace falta guardarlo). */
export async function reportHtml(room: Room25D): Promise<Blob> {
  const res = await fetch(`${BASE}/report`, json('POST', room))
  if (!res.ok) throw new ApiError(res.status, `HTTP ${res.status}`)
  return res.blob()
}
