# Store (`src/store/index.ts`, Zustand)

- `useStore` es el hook completo; selectores listos: `useRoom()` → `Room25D`, `useAnalysis()` → `AnalysisResult | null`, `useSelection()` → `string[]`.
- Estado: `room`, `roomId` (id en backend o `null`), `selection` (ids), `highlightId` (hover en métricas), `analysis`, `analysisStatus` (`idle | loading | error`), `analysisError`.
- También: `history` ({past, future} de rooms), `scenarios` ({name, summary, savedAt}[]), `tool` (`select | polygon | seat`), `snapStep` (m, 0 = off), `showHeatmap`, `viewMode` (`2d | 3d`), `notice`.
- Escribir: `updateRoom(fn)` (registra undo), `setRoom(room, {reset, roomId})` (cargar otro salón), `undo()`, `redo()`, `select(ids)`.
- Cada cambio de `room` dispara `POST /api/analyze` con debounce de 300 ms; cancela peticiones viejas e ignora respuestas obsoletas (`analysisScheduler.ts`).
- `reanalyze()` fuerza un nuevo análisis del room actual.
- `room` se reemplaza de forma inmutable: compara por referencia (`room.objects`, `room.people`…) para memoizar.
- Fuera de React: `useStore.getState()` / `useStore.subscribe(...)`.
- Undo/redo puro en `history.ts` (límite 100 pasos).
- Lógica geométrica del salón (mover, rotar, duplicar, sentar) en `src/editor2d/geometry.ts`.
