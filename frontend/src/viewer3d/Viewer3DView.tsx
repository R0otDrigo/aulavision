import { OrbitControls, PerspectiveCamera, useGLTF } from '@react-three/drei'
import { Canvas, useThree } from '@react-three/fiber'
import { Component, Suspense, useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import * as THREE from 'three'
import type { AnalysisResult, Observer, Room25D } from '../api/types'
import { computeFraming, gazeDirection, horizontalToVerticalFov, MAX_FOV_DEG, worldToThree } from './math'
import { RoomScene } from './Scene'

export interface Viewer3DViewProps {
  room: Room25D
  analysis: AnalysisResult | null
  scanUrl?: string | null
}

function TeacherCamera({ observer, tiltDeg }: { observer: Observer; tiltDeg: number }) {
  const ref = useRef<THREE.PerspectiveCamera>(null)
  const { width, height } = useThree((s) => s.size)
  const { vFovDeg } = horizontalToVerticalFov(observer.fov_deg ?? 120, width / Math.max(height, 1))
  const [x, y] = observer.position
  const facing = observer.facing_deg ?? 90
  const eye = observer.eye_height ?? 1.65

  useLayoutEffect(() => {
    const cam = ref.current
    if (!cam) return
    const p = worldToThree(x, y, eye)
    const d = gazeDirection(facing, tiltDeg)
    cam.position.set(...p)
    cam.lookAt(p[0] + d[0], p[1] + d[1], p[2] + d[2])
    cam.updateProjectionMatrix()
  }, [x, y, eye, facing, tiltDeg, vFovDeg])

  return <PerspectiveCamera ref={ref} makeDefault fov={vFovDeg} near={0.05} far={200} />
}

function Scan({ url, opacity }: { url: string; opacity: number }) {
  const { scene } = useGLTF(url)
  // Copia con materiales propios para poder cambiar la opacidad sin tocar la caché de useGLTF.
  const { root, materials } = useMemo(() => {
    const root = scene.clone(true)
    const materials: THREE.Material[] = []
    root.traverse((o) => {
      const mesh = o as THREE.Mesh
      if (!mesh.isMesh) return
      mesh.material = Array.isArray(mesh.material) ? mesh.material.map((m) => m.clone()) : mesh.material.clone()
      materials.push(...(Array.isArray(mesh.material) ? mesh.material : [mesh.material]))
    })
    return { root, materials }
  }, [scene])
  useEffect(() => () => materials.forEach((m) => m.dispose()), [materials])
  useEffect(() => {
    materials.forEach((m) => {
      m.transparent = opacity < 1
      m.opacity = opacity
      m.depthWrite = opacity >= 1
    })
  }, [materials, opacity])
  // shortcut: asume que el GLB ya está en metros, Y arriba (glTF) y alineado al origen del plano; si no, añadir transformación de registro.
  return <primitive object={root} />
}

class ScanErrorBoundary extends Component<{ onError: (msg: string) => void; children: ReactNode }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  componentDidCatch(error: Error) {
    this.props.onError(error.message || 'error desconocido')
  }
  render() {
    return this.state.failed ? null : this.props.children
  }
}

export function Viewer3DView({ room, analysis, scanUrl }: Viewer3DViewProps) {
  const ids = useId()
  const observers = room.observers ?? []
  const [showHeatmap, setShowHeatmap] = useState(true)
  const [heatmapAtTarget, setHeatmapAtTarget] = useState(false)
  const [observerId, setObserverId] = useState<string>('')
  const [teacherView, setTeacherView] = useState(false)
  const [tiltDeg, setTiltDeg] = useState(10)
  const [showScan, setShowScan] = useState(true)
  const [scanOpacity, setScanOpacity] = useState(0.6)
  const [localUrl, setLocalUrl] = useState<string | null>(null)
  const [scanError, setScanError] = useState<{ url: string; msg: string } | null>(null)

  const observer = observers.find((o) => o.id === observerId) ?? observers[0]
  const framing = useMemo(() => computeFraming(room.boundary), [room.boundary])
  const activeScan = localUrl ?? scanUrl ?? null
  const fovClamped = (observer?.fov_deg ?? 120) > MAX_FOV_DEG

  // Libera el object URL del GLB local al reemplazarlo o al desmontar.
  useEffect(() => {
    if (!localUrl) return
    return () => {
      useGLTF.clear(localUrl)
      URL.revokeObjectURL(localUrl)
    }
  }, [localUrl])

  const inTeacherView = teacherView && !!observer
  const label = 'text-xs text-slate-700'

  return (
    <div className="relative h-full min-h-[400px] w-full overflow-hidden bg-slate-100">
      <Canvas shadows aria-label="Vista 3D del salón">
        <color attach="background" args={['#f1f5f9']} />
        <ambientLight intensity={0.6} />
        <directionalLight position={[5, 10, 5]} intensity={1.2} castShadow />
        {inTeacherView ? (
          <TeacherCamera observer={observer} tiltDeg={tiltDeg} />
        ) : (
          <>
            <PerspectiveCamera makeDefault position={framing.position} fov={50} near={0.05} far={500} />
            <OrbitControls makeDefault target={framing.target} />
          </>
        )}
        <RoomScene room={room} analysis={analysis} showHeatmap={showHeatmap} heatmapAtTarget={heatmapAtTarget} />
        {activeScan && showScan && (
          <ScanErrorBoundary key={activeScan} onError={(msg) => setScanError({ url: activeScan, msg })}>
            <Suspense fallback={null}>
              <Scan url={activeScan} opacity={scanOpacity} />
            </Suspense>
          </ScanErrorBoundary>
        )}
      </Canvas>

      <section
        aria-label="Controles del visor 3D"
        className="absolute left-2 top-2 flex w-64 flex-col gap-2 rounded-lg bg-white/90 p-3 text-sm shadow"
      >
        <label className="flex items-center gap-2">
          <input type="checkbox" checked={showHeatmap} disabled={!analysis} onChange={(e) => setShowHeatmap(e.target.checked)} />
          Mapa de calor {!analysis && <span className={label}>(sin análisis)</span>}
        </label>
        <label className="flex items-center gap-2">
          <input
            type="checkbox"
            checked={heatmapAtTarget}
            disabled={!analysis || !showHeatmap}
            onChange={(e) => setHeatmapAtTarget(e.target.checked)}
          />
          A la altura de evaluación
        </label>

        <hr className="border-slate-200" />

        {observers.length === 0 ? (
          <p className={label}>No hay observadores en el salón.</p>
        ) : (
          <>
            <label htmlFor={`${ids}-obs`} className={label}>
              Observador
            </label>
            <select
              id={`${ids}-obs`}
              className="rounded border border-slate-300 px-1 py-0.5"
              value={observer?.id}
              onChange={(e) => setObserverId(e.target.value)}
            >
              {observers.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.id}
                </option>
              ))}
            </select>
            <button
              type="button"
              aria-pressed={inTeacherView}
              className="rounded bg-violet-600 px-2 py-1 text-white hover:bg-violet-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-violet-400"
              onClick={() => setTeacherView((v) => !v)}
            >
              {inTeacherView ? 'Volver a la órbita' : 'Ver desde los ojos del profesor'}
            </button>
            <label htmlFor={`${ids}-tilt`} className={label}>
              Inclinación hacia abajo: {tiltDeg}°
            </label>
            <input id={`${ids}-tilt`} type="range" min={0} max={45} value={tiltDeg} onChange={(e) => setTiltDeg(Number(e.target.value))} />
            {inTeacherView && fovClamped && (
              <p role="status" className="text-xs text-amber-700">
                El campo de visión ({observer.fov_deg}°) supera {MAX_FOV_DEG}°; se muestra limitado a {MAX_FOV_DEG}°.
              </p>
            )}
          </>
        )}

        <hr className="border-slate-200" />

        <label className="flex items-center gap-2">
          <input type="checkbox" checked={showScan} disabled={!activeScan} onChange={(e) => setShowScan(e.target.checked)} />
          Escaneo 3D {!activeScan && <span className={label}>(ninguno)</span>}
        </label>
        <label htmlFor={`${ids}-op`} className={label}>
          Opacidad del escaneo: {Math.round(scanOpacity * 100)}%
        </label>
        <input
          id={`${ids}-op`}
          type="range"
          min={0.1}
          max={1}
          step={0.05}
          value={scanOpacity}
          disabled={!activeScan}
          onChange={(e) => setScanOpacity(Number(e.target.value))}
        />
        <label htmlFor={`${ids}-file`} className={label}>
          Cargar GLB local
        </label>
        <input
          id={`${ids}-file`}
          type="file"
          accept=".glb,model/gltf-binary"
          className="text-xs"
          onChange={(e) => {
            const f = e.target.files?.[0]
            if (f) setLocalUrl(URL.createObjectURL(f))
          }}
        />
        {scanError && scanError.url === activeScan && (
          <p role="alert" className="text-xs text-red-700">
            No se pudo cargar el escaneo: {scanError.msg}
          </p>
        )}
      </section>
    </div>
  )
}
