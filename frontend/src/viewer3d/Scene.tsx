// Mallas del salón. Todo se dibuja en coordenadas del mundo (Z arriba) dentro de un grupo
// rotado con WORLD_TO_THREE_ROTATION (ver math.ts).
import { useEffect, useMemo } from 'react'
import * as THREE from 'three'
import type { AnalysisResult, Observer, Person, Room25D, RoomObject } from '../api/types'
import { heatmapPixels, WALL_HEIGHT, WORLD_TO_THREE_ROTATION } from './math'

type Pt = [number, number]

/** Libera el recurso (geometría/textura) cuando se reemplaza o al desmontar. */
function useDispose(value: { dispose(): void }) {
  useEffect(() => () => value.dispose(), [value])
}

const shapeOf = (pts: Pt[]) => new THREE.Shape(pts.map(([x, y]) => new THREE.Vector2(x, y)))

function wallsGeometry(boundary: Pt[]): THREE.BufferGeometry {
  const pos: number[] = []
  boundary.forEach(([ax, ay], i) => {
    const [bx, by] = boundary[(i + 1) % boundary.length]
    pos.push(ax, ay, 0, bx, by, 0, bx, by, WALL_HEIGHT, ax, ay, 0, bx, by, WALL_HEIGHT, ax, ay, WALL_HEIGHT)
  })
  const g = new THREE.BufferGeometry()
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3))
  g.computeVertexNormals()
  return g
}

const TYPE_COLOR: Record<RoomObject['type'], string> = {
  student_desk: '#b45309',
  chair: '#64748b',
  teacher_desk: '#7c2d12',
  whiteboard: '#f8fafc',
  wall: '#cbd5e1',
  column: '#94a3b8',
  door: '#a16207',
  window: '#38bdf8',
  shelf: '#78350f',
  other: '#a855f7',
}

// Geometrías unitarias compartidas por todas las personas (se escalan por instancia).
const UNIT_CYLINDER = new THREE.CylinderGeometry(1, 1, 1, 16)
const UNIT_SPHERE = new THREE.SphereGeometry(1, 16, 12)
const UNIT_CONE = new THREE.ConeGeometry(1, 1, 16)

function ObjectMesh({ obj }: { obj: RoomObject }) {
  const zMin = obj.z_min ?? 0
  const geom = useMemo(
    () => new THREE.ExtrudeGeometry(shapeOf(obj.footprint), { depth: Math.max(obj.z_max - zMin, 0.01), bevelEnabled: false }),
    [obj.footprint, obj.z_max, zMin],
  )
  useDispose(geom)
  const glass = obj.type === 'door' || obj.type === 'window'
  return (
    <mesh geometry={geom} position={[0, 0, zMin]} castShadow={!glass}>
      <meshStandardMaterial color={TYPE_COLOR[obj.type]} transparent={glass} opacity={glass ? 0.35 : 1} depthWrite={!glass} />
    </mesh>
  )
}

function PersonMesh({ person }: { person: Person }) {
  const r = person.radius ?? 0.23
  const h = person.height ?? 1.25
  const headR = Math.min(0.12, r * 0.6)
  const bodyH = h - 2 * headR
  const color = person.role === 'teacher' ? '#2563eb' : '#f59e0b'
  return (
    <group position={[person.position[0], person.position[1], 0]}>
      <mesh geometry={UNIT_CYLINDER} rotation={[Math.PI / 2, 0, 0]} scale={[r, bodyH, r]} position={[0, 0, bodyH / 2]}>
        <meshStandardMaterial color={color} />
      </mesh>
      <mesh geometry={UNIT_SPHERE} scale={headR} position={[0, 0, h - headR]}>
        <meshStandardMaterial color="#fcd9b6" />
      </mesh>
    </group>
  )
}

function ObserverMesh({ observer }: { observer: Observer }) {
  const eye = observer.eye_height ?? 1.65
  const facing = observer.facing_deg ?? 90
  const fov = Math.min(observer.fov_deg ?? 120, 360)
  const dist = observer.max_distance ?? 15
  const sector = useMemo(
    () => new THREE.CircleGeometry(dist, 48, ((facing - fov / 2) * Math.PI) / 180, (fov * Math.PI) / 180),
    [dist, facing, fov],
  )
  useDispose(sector)
  const [x, y] = observer.position
  return (
    <group position={[x, y, 0]}>
      {/* Cuerpo cónico (distinto de los alumnos) */}
      <mesh geometry={UNIT_CONE} rotation={[Math.PI / 2, 0, 0]} scale={[0.28, eye - 0.15, 0.28]} position={[0, 0, (eye - 0.15) / 2]}>
        <meshStandardMaterial color="#7c3aed" />
      </mesh>
      <mesh geometry={UNIT_SPHERE} scale={0.13} position={[0, 0, eye]}>
        <meshStandardMaterial color="#c4b5fd" />
      </mesh>
      {/* Cono de visión sobre el piso */}
      <mesh geometry={sector} position={[0, 0, 0.03]} renderOrder={2}>
        <meshBasicMaterial color="#8b5cf6" transparent opacity={0.18} depthWrite={false} side={THREE.DoubleSide} />
      </mesh>
    </group>
  )
}

function Heatmap({ grid, z }: { grid: AnalysisResult['visibility_grid']; z: number }) {
  const texture = useMemo(() => {
    const t = new THREE.DataTexture(heatmapPixels(grid), grid.cols, grid.rows, THREE.RGBAFormat)
    t.magFilter = THREE.NearestFilter
    t.colorSpace = THREE.SRGBColorSpace
    t.needsUpdate = true
    return t
  }, [grid])
  const w = grid.cols * grid.resolution
  const h = grid.rows * grid.resolution
  const plane = useMemo(() => new THREE.PlaneGeometry(w, h), [w, h])
  useDispose(texture)
  useDispose(plane)
  return (
    <mesh geometry={plane} position={[grid.origin[0] + w / 2, grid.origin[1] + h / 2, z]} renderOrder={1}>
      <meshBasicMaterial map={texture} transparent depthWrite={false} side={THREE.DoubleSide} />
    </mesh>
  )
}

export interface SceneProps {
  room: Room25D
  analysis: AnalysisResult | null
  showHeatmap: boolean
  heatmapAtTarget: boolean
}

export function RoomScene({ room, analysis, showHeatmap, heatmapAtTarget }: SceneProps) {
  const floor = useMemo(() => new THREE.ShapeGeometry(shapeOf(room.boundary)), [room.boundary])
  const walls = useMemo(() => wallsGeometry(room.boundary), [room.boundary])
  useDispose(floor)
  useDispose(walls)
  const targetZ = room.analysis_config?.target_height ?? 0.75

  return (
    <group rotation={WORLD_TO_THREE_ROTATION}>
      <mesh geometry={floor} receiveShadow>
        <meshStandardMaterial color="#e2e8f0" />
      </mesh>
      <mesh geometry={walls}>
        <meshStandardMaterial color="#94a3b8" transparent opacity={0.15} side={THREE.DoubleSide} depthWrite={false} />
      </mesh>
      {room.objects?.map((o) => <ObjectMesh key={o.id} obj={o} />)}
      {room.people?.map((p) => <PersonMesh key={p.id} person={p} />)}
      {room.observers?.map((o) => <ObserverMesh key={o.id} observer={o} />)}
      {showHeatmap && analysis && <Heatmap grid={analysis.visibility_grid} z={heatmapAtTarget ? targetZ : 0.02} />}
    </group>
  )
}
