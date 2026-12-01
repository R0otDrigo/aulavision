// Recalcula el análisis con debounce, cancelando peticiones viejas e ignorando respuestas obsoletas.
export interface SchedulerHandlers<R, A> {
  analyze: (room: R, signal: AbortSignal) => Promise<A>
  onStart: () => void
  onResult: (result: A) => void
  onError: (message: string) => void
}

export function createAnalysisScheduler<R, A>(h: SchedulerHandlers<R, A>, delayMs = 300) {
  let timer: ReturnType<typeof setTimeout> | undefined
  let controller: AbortController | undefined
  let seq = 0

  function run(room: R) {
    controller?.abort()
    const ctrl = new AbortController()
    controller = ctrl
    const mine = ++seq
    h.onStart()
    h.analyze(room, ctrl.signal).then(
      (res) => {
        if (mine === seq) h.onResult(res)
      },
      (err: unknown) => {
        if (mine !== seq || ctrl.signal.aborted) return
        h.onError(err instanceof Error ? err.message : String(err))
      },
    )
  }

  return {
    /** Programa un análisis de `room` tras `delayMs` sin más cambios. */
    schedule(room: R) {
      clearTimeout(timer)
      timer = setTimeout(() => run(room), delayMs)
    },
    /** Cancela lo pendiente y lo que esté en vuelo. */
    cancel() {
      clearTimeout(timer)
      controller?.abort()
      seq++
    },
  }
}
