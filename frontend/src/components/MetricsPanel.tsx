import { useState } from 'react'
import { reanalyze, useStore } from '../store'
import { Btn, Section } from './ui'

const pct = (v: number) => `${(v * 100).toFixed(1)} %`

export function MetricsPanel() {
  const analysis = useStore((s) => s.analysis)
  const status = useStore((s) => s.analysisStatus)
  const error = useStore((s) => s.analysisError)
  const threshold = useStore((s) => s.room.analysis_config?.visible_threshold ?? 0.5)
  const setHighlight = useStore((s) => s.setHighlight)
  const select = useStore((s) => s.select)

  const sm = analysis?.summary
  const atRisk = (analysis?.per_student ?? []).filter((s) => s.visible_fraction < threshold).sort((a, b) => a.visible_fraction - b.visible_fraction)
  const occluders = (analysis?.occluders_ranking ?? []).slice(0, 5)

  return (
    <>
      <Section title="Análisis">
        <div aria-live="polite" className="mb-2 text-sm">
          {status === 'loading' && <span className="text-blue-700">Calculando…</span>}
          {status === 'error' && (
            <div role="alert" className="rounded border border-red-300 bg-red-50 p-2 text-red-800">
              <p className="font-medium">El análisis falló</p>
              <p className="break-words text-xs">{error}</p>
              <Btn className="mt-1" onClick={reanalyze}>Reintentar</Btn>
            </div>
          )}
          {status === 'idle' && !analysis && <span className="text-slate-500">Sin resultados todavía.</span>}
        </div>
        {sm && (
          <dl className={`grid grid-cols-2 gap-x-2 gap-y-1 text-sm ${status === 'loading' ? 'opacity-60' : ''}`}>
            <dt className="text-slate-600">No supervisado</dt>
            <dd className="text-right text-lg font-semibold text-red-700">{pct(sm.unsupervised_fraction)}</dd>
            <dt className="text-slate-600">Área ciega</dt>
            <dd className="text-right">{sm.unsupervised_area_m2.toFixed(2)} / {sm.total_area_m2.toFixed(2)} m²</dd>
            <dt className="text-slate-600">Alumnos en riesgo</dt>
            <dd className="text-right">{sm.students_at_risk}</dd>
            <dt className="text-slate-600">Tiempo de cálculo</dt>
            <dd className="text-right">{Math.round(sm.compute_ms)} ms</dd>
          </dl>
        )}
      </Section>

      {analysis && (
        <Section title={`Alumnos en riesgo (< ${pct(threshold)} visible)`}>
          {atRisk.length === 0 ? (
            <p className="text-sm text-slate-500">Ninguno.</p>
          ) : (
            <ul className="max-h-40 overflow-y-auto text-sm">
              {atRisk.map((s) => (
                <li key={s.person_id}>
                  <button
                    type="button"
                    className="flex w-full justify-between rounded px-1 py-0.5 text-left hover:bg-orange-50"
                    onClick={() => select([s.desk_id ?? s.person_id])}
                    onMouseEnter={() => setHighlight(s.desk_id ?? s.person_id)}
                    onMouseLeave={() => setHighlight(null)}
                  >
                    <span className="font-mono">{s.person_id}</span>
                    <span className="text-red-700">{pct(s.visible_fraction)}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Section>
      )}

      {analysis && (
        <Section title="Principales oclusores">
          {occluders.length === 0 ? (
            <p className="text-sm text-slate-500">Sin oclusores relevantes.</p>
          ) : (
            <ol className="text-sm">
              {occluders.map((o, i) => (
                <li
                  key={o.id}
                  className="flex justify-between rounded px-1 py-0.5 hover:bg-orange-50"
                  onMouseEnter={() => setHighlight(o.id)}
                  onMouseLeave={() => setHighlight(null)}
                >
                  <span>
                    {i + 1}. <span className="font-mono">{o.id}</span> <span className="text-xs text-slate-500">({o.kind === 'person' ? 'persona' : 'objeto'})</span>
                  </span>
                  <span>{o.blind_area_m2.toFixed(2)} m²</span>
                </li>
              ))}
            </ol>
          )}
        </Section>
      )}

      <Scenarios />
    </>
  )
}

function Scenarios() {
  const scenarios = useStore((s) => s.scenarios)
  const canSave = useStore((s) => !!s.analysis)
  const save = useStore((s) => s.saveScenario)
  const remove = useStore((s) => s.removeScenario)
  const [name, setName] = useState('')
  return (
    <Section title="Escenarios">
      <form
        className="flex gap-1"
        onSubmit={(e) => {
          e.preventDefault()
          save(name.trim() || `Escenario ${scenarios.length + 1}`)
          setName('')
        }}
      >
        <input aria-label="Nombre del escenario" placeholder="Nombre" className="min-w-0 flex-1 rounded border border-slate-300 px-2 py-1 text-sm" value={name} onChange={(e) => setName(e.target.value)} />
        <Btn type="submit" disabled={!canSave}>Guardar escenario</Btn>
      </form>
      {scenarios.length > 0 && (
        <table className="mt-2 w-full text-xs">
          <thead className="text-left text-slate-500">
            <tr>
              <th className="font-medium">Escenario</th>
              <th className="text-right font-medium">No superv.</th>
              <th className="text-right font-medium">m²</th>
              <th className="text-right font-medium">Riesgo</th>
              <th><span className="sr-only">Acciones</span></th>
            </tr>
          </thead>
          <tbody>
            {scenarios.map((s, i) => (
              <tr key={i} className="border-t border-slate-100">
                <td className="truncate py-0.5">{s.name}</td>
                <td className="text-right">{pct(s.summary.unsupervised_fraction)}</td>
                <td className="text-right">{s.summary.unsupervised_area_m2.toFixed(1)}</td>
                <td className="text-right">{s.summary.students_at_risk}</td>
                <td className="text-right">
                  <button type="button" className="px-1 text-slate-400 hover:text-red-600" aria-label={`Quitar ${s.name}`} onClick={() => remove(i)}>×</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Section>
  )
}
