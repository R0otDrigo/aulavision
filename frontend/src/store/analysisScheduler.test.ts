import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createAnalysisScheduler } from './analysisScheduler'

/** fetch simulado: cada llamada queda pendiente hasta resolverla a mano. */
function fakeAnalyze() {
  const calls: { room: string; signal: AbortSignal; resolve: (v: string) => void; reject: (e: Error) => void }[] = []
  const analyze = (room: string, signal: AbortSignal) =>
    new Promise<string>((resolve, reject) => {
      calls.push({ room, signal, resolve, reject })
      signal.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
    })
  return { calls, analyze }
}

describe('scheduler de análisis', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  const setup = () => {
    const f = fakeAnalyze()
    const results: string[] = []
    const errors: string[] = []
    const s = createAnalysisScheduler<string, string>({ analyze: f.analyze, onStart: () => {}, onResult: (r) => results.push(r), onError: (e) => errors.push(e) }, 300)
    return { ...f, results, errors, s }
  }

  it('debounce: varios cambios seguidos → una sola petición con el último room', () => {
    const t = setup()
    t.s.schedule('a')
    vi.advanceTimersByTime(100)
    t.s.schedule('b')
    vi.advanceTimersByTime(299)
    expect(t.calls).toHaveLength(0)
    vi.advanceTimersByTime(1)
    expect(t.calls.map((c) => c.room)).toEqual(['b'])
  })

  it('cancela la petición vieja e ignora su respuesta tardía', async () => {
    const t = setup()
    t.s.schedule('a')
    vi.advanceTimersByTime(300)
    t.s.schedule('b')
    vi.advanceTimersByTime(300)
    expect(t.calls[0].signal.aborted).toBe(true)
    t.calls[0].resolve('res-a') // llega tarde: se ignora
    t.calls[1].resolve('res-b')
    await vi.runAllTimersAsync()
    expect(t.results).toEqual(['res-b'])
    expect(t.errors).toEqual([]) // el abort no se muestra como error
  })

  it('un 500 del backend se reporta como error', async () => {
    const t = setup()
    t.s.schedule('a')
    vi.advanceTimersByTime(300)
    t.calls[0].reject(new Error('HTTP 500: engine no implementado'))
    await vi.runAllTimersAsync()
    expect(t.errors).toEqual(['HTTP 500: engine no implementado'])
  })
})
