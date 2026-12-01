import { memo, useMemo } from 'react'
import { Group, Image as KImage, Line } from 'react-konva'
import type { BlindZone, VisibilityGrid } from '../api/types'
import { PX_PER_M, worldToCanvas, type Vec2 } from '../editor2d/geometry'
import { gridPixels } from './colormap'

/** Grilla de visibilidad (una celda = un pixel de un canvas offscreen, escalado) + zonas ciegas. */
export const HeatmapLayer = memo(function HeatmapLayer({ grid, zones }: { grid: VisibilityGrid; zones: BlindZone[] }) {
  const image = useMemo(() => {
    if (!grid.cols || !grid.rows) return null
    const canvas = document.createElement('canvas')
    canvas.width = grid.cols
    canvas.height = grid.rows
    const ctx = canvas.getContext('2d')
    if (!ctx) return null
    ctx.putImageData(new ImageData(gridPixels(grid) as Uint8ClampedArray<ArrayBuffer>, grid.cols, grid.rows), 0, 0)
    return canvas
  }, [grid])

  // Esquina superior izquierda en lienzo = (origin.x, origin.y + alto) en mundo.
  const [x, y] = worldToCanvas([grid.origin[0], grid.origin[1] + grid.rows * grid.resolution])
  return (
    <Group listening={false}>
      {image && (
        <KImage
          image={image}
          x={x}
          y={y}
          width={grid.cols * grid.resolution * PX_PER_M}
          height={grid.rows * grid.resolution * PX_PER_M}
          imageSmoothingEnabled={false}
        />
      )}
      {zones.map((z, i) => (
        <Line
          key={i}
          points={z.exterior.flatMap((p) => worldToCanvas(p as Vec2))}
          closed
          stroke="#dc2626"
          strokeWidth={2}
          strokeScaleEnabled={false}
          dash={[6, 4]}
          fill="rgba(220,38,38,0.08)"
        />
      ))}
    </Group>
  )
})
