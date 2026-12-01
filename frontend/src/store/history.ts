// Historial undo/redo puro: pilas inmutables de snapshots.
export interface History<T> {
  past: T[]
  future: T[]
}

export const HISTORY_LIMIT = 100

export const emptyHistory = <T>(): History<T> => ({ past: [], future: [] })

/** Registra `prev` como estado anterior; borra el futuro. */
export const record = <T>(h: History<T>, prev: T): History<T> => ({
  past: [...h.past, prev].slice(-HISTORY_LIMIT),
  future: [],
})

/** Devuelve el estado al que volver y el historial nuevo, o null si no hay nada. */
export function undo<T>(h: History<T>, current: T): { state: T; history: History<T> } | null {
  if (!h.past.length) return null
  return { state: h.past[h.past.length - 1], history: { past: h.past.slice(0, -1), future: [current, ...h.future] } }
}

export function redo<T>(h: History<T>, current: T): { state: T; history: History<T> } | null {
  if (!h.future.length) return null
  return { state: h.future[0], history: { past: [...h.past, current], future: h.future.slice(1) } }
}
