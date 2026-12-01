import { useAnalysis, useRoom } from '../store'
import { Viewer3DView } from './Viewer3DView'

/** Visor 3D conectado al store del editor (sin props). */
export function Viewer3D() {
  return <Viewer3DView room={useRoom()} analysis={useAnalysis()} />
}
