import { useEffect, useLayoutEffect, useRef } from 'react'
import { useStore } from '../store'
import { deleteSelection, duplicateSelection, nudgeSelection } from './actions'

interface Opts {
  polygonActive: boolean
  finishPolygon: () => void
  cancelPolygon: () => void
}

/** Atajos: Supr borrar, Ctrl+Z/Y deshacer/rehacer, Ctrl+D duplicar, flechas mover, Esc/Enter. */
export function useEditorKeys(opts: Opts) {
  const ref = useRef(opts)
  useLayoutEffect(() => {
    ref.current = opts
  })
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const t = e.target as HTMLElement | null
      if (t && (t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName))) return
      const s = useStore.getState()
      if (s.viewMode !== '2d') return
      const mod = e.ctrlKey || e.metaKey
      const key = e.key.toLowerCase()
      const o = ref.current
      if (mod && key === 'z') s[e.shiftKey ? 'redo' : 'undo']()
      else if (mod && key === 'y') s.redo()
      else if (mod && key === 'd') duplicateSelection()
      else if (key === 'delete' || key === 'backspace') deleteSelection()
      else if (key === 'enter' && o.polygonActive) o.finishPolygon()
      else if (key === 'escape') {
        if (o.polygonActive) o.cancelPolygon()
        else if (s.tool !== 'select') s.setTool('select')
        else s.select([])
      } else if (key.startsWith('arrow') && s.selection.length) {
        const d = (s.snapStep || 0.05) * (e.shiftKey ? 10 : 1)
        const v = { arrowleft: [-d, 0], arrowright: [d, 0], arrowup: [0, d], arrowdown: [0, -d] }[key] as [number, number]
        nudgeSelection(v)
      } else return
      e.preventDefault()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])
}
