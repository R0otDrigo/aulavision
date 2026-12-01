import { Component, lazy, Suspense, useEffect, type ReactNode } from 'react'
import { loadSample } from './components/fileActions'
import { MetricsPanel } from './components/MetricsPanel'
import { Palette } from './components/Palette'
import { PropertiesPanel } from './components/PropertiesPanel'
import { Toolbar } from './components/Toolbar'
import { Editor2D } from './editor2d/Editor2D'
import { reanalyze, useStore } from './store'

// El visor 3D lo mantiene otro módulo; se carga bajo demanda.
const Viewer3D = lazy(() => import('./viewer3d').then((m) => ({ default: m.Viewer3D })))

export default function App() {
  const viewMode = useStore((s) => s.viewMode)

  useEffect(() => {
    // Arranca con el aula estándar; si no hay backend, queda el salón vacío y se analiza igual.
    loadSample('aula_estandar').then(reanalyze)
  }, [])

  return (
    <div className="flex h-screen flex-col bg-slate-50 text-slate-800">
      <Toolbar />
      <NoticeBar />
      <div className="flex min-h-0 flex-1">
        {viewMode === '2d' && <Palette />}
        <main className="relative min-w-0 flex-1">
          {viewMode === '2d' ? (
            <Editor2D />
          ) : (
            <ErrorBoundary>
              <Suspense fallback={<p className="p-4 text-sm text-slate-500">Cargando visor 3D…</p>}>
                <Viewer3D />
              </Suspense>
            </ErrorBoundary>
          )}
        </main>
        <aside aria-label="Propiedades y métricas" className="w-80 shrink-0 overflow-y-auto border-l border-slate-200 bg-white">
          <PropertiesPanel />
          <MetricsPanel />
        </aside>
      </div>
    </div>
  )
}

function NoticeBar() {
  const notice = useStore((s) => s.notice)
  const notify = useStore((s) => s.notify)
  if (!notice) return null
  const err = notice.kind === 'error'
  return (
    <div role={err ? 'alert' : 'status'} className={`flex items-center gap-2 px-3 py-1.5 text-sm ${err ? 'bg-red-50 text-red-800' : 'bg-blue-50 text-blue-800'}`}>
      <span className="flex-1">{notice.text}</span>
      <button type="button" className="px-2" aria-label="Cerrar aviso" onClick={() => notify(null)}>×</button>
    </div>
  )
}

/** Si el visor 3D falla, el resto de la app sigue funcionando. */
class ErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null }
  static getDerivedStateFromError(error: Error) {
    return { error }
  }
  render() {
    return this.state.error ? <p role="alert" className="p-4 text-sm text-red-700">El visor 3D falló: {this.state.error.message}</p> : this.props.children
  }
}
