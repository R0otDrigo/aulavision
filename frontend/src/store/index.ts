// Store global (Zustand). El visor 3D lee `room` y `analysis` con useRoom()/useAnalysis().
import { create } from 'zustand'
import { analyzeRoom } from '../api/client'
import type { AnalysisResult, Room25D, Summary } from '../api/types'
import { emptyRoom } from '../editor2d/geometry'
import { createAnalysisScheduler } from './analysisScheduler'
import { emptyHistory, record, redo, undo, type History } from './history'

export type Tool = 'select' | 'polygon' | 'seat'
export type AnalysisStatus = 'idle' | 'loading' | 'error'

export interface Scenario {
  name: string
  summary: Summary
  savedAt: string
}

export interface Notice {
  kind: 'error' | 'info'
  text: string
}

export interface AppState {
  room: Room25D
  /** Id en el backend si el salón está guardado. */
  roomId: string | null
  /** Ids seleccionados (objetos, personas u observadores). */
  selection: string[]
  /** Id resaltado temporalmente (hover en métricas). */
  highlightId: string | null
  analysis: AnalysisResult | null
  analysisStatus: AnalysisStatus
  analysisError: string | null
  history: History<Room25D>
  scenarios: Scenario[]
  tool: Tool
  /** Paso de snap en metros; 0 = sin snap. */
  snapStep: number
  showHeatmap: boolean
  viewMode: '2d' | '3d'
  notice: Notice | null

  /** Reemplaza el salón. `reset` borra historial/selección/análisis (cargar otro salón). */
  setRoom: (room: Room25D, opts?: { reset?: boolean; roomId?: string | null }) => void
  /** Cambio editable del salón (registrado en el historial). */
  updateRoom: (fn: (room: Room25D) => Room25D) => void
  undo: () => void
  redo: () => void
  select: (ids: string[]) => void
  setHighlight: (id: string | null) => void
  setTool: (tool: Tool) => void
  setSnapStep: (step: number) => void
  toggleHeatmap: () => void
  setViewMode: (mode: '2d' | '3d') => void
  setRoomId: (id: string | null) => void
  notify: (notice: Notice | null) => void
  saveScenario: (name: string) => void
  removeScenario: (index: number) => void
}

export const useStore = create<AppState>()((set, get) => ({
  room: emptyRoom(),
  roomId: null,
  selection: [],
  highlightId: null,
  analysis: null,
  analysisStatus: 'idle',
  analysisError: null,
  history: emptyHistory(),
  scenarios: [],
  tool: 'select',
  snapStep: 0.05,
  showHeatmap: true,
  viewMode: '2d',
  notice: null,

  setRoom: (room, opts) =>
    set((s) =>
      opts?.reset
        ? { room, roomId: opts.roomId ?? null, history: emptyHistory(), selection: [], highlightId: null, analysis: null }
        : { room, history: record(s.history, s.room), ...(opts && 'roomId' in opts ? { roomId: opts.roomId } : {}) },
    ),
  updateRoom: (fn) => {
    const s = get()
    const next = fn(s.room)
    if (next !== s.room) set({ room: next, history: record(s.history, s.room) })
  },
  undo: () => {
    const s = get()
    const r = undo(s.history, s.room)
    if (r) set({ room: r.state, history: r.history, selection: [] })
  },
  redo: () => {
    const s = get()
    const r = redo(s.history, s.room)
    if (r) set({ room: r.state, history: r.history, selection: [] })
  },
  select: (selection) => set({ selection }),
  setHighlight: (highlightId) => set({ highlightId }),
  setTool: (tool) => set({ tool }),
  setSnapStep: (snapStep) => set({ snapStep }),
  toggleHeatmap: () => set((s) => ({ showHeatmap: !s.showHeatmap })),
  setViewMode: (viewMode) => set({ viewMode }),
  setRoomId: (roomId) => set({ roomId }),
  notify: (notice) => set({ notice }),
  saveScenario: (name) => {
    const summary = get().analysis?.summary
    if (summary) set((s) => ({ scenarios: [...s.scenarios, { name, summary, savedAt: new Date().toISOString() }] }))
  },
  removeScenario: (i) => set((s) => ({ scenarios: s.scenarios.filter((_, j) => j !== i) })),
}))

// Selectores para consumidores externos (visor 3D, paneles).
export const useRoom = () => useStore((s) => s.room)
export const useAnalysis = () => useStore((s) => s.analysis)
export const useSelection = () => useStore((s) => s.selection)

// Cada cambio de `room` reprograma el análisis (debounce 300 ms, cancela lo viejo).
const scheduler = createAnalysisScheduler<Room25D, AnalysisResult>({
  analyze: analyzeRoom,
  onStart: () => useStore.setState({ analysisStatus: 'loading' }),
  onResult: (analysis) => useStore.setState({ analysis, analysisStatus: 'idle', analysisError: null }),
  onError: (analysisError) => useStore.setState({ analysisStatus: 'error', analysisError }),
})
useStore.subscribe((s, prev) => {
  if (s.room !== prev.room) scheduler.schedule(s.room)
})
export const reanalyze = () => scheduler.schedule(useStore.getState().room)
