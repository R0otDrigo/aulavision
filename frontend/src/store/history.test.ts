import { describe, expect, it } from 'vitest'
import { HISTORY_LIMIT, emptyHistory, record, redo, undo } from './history'

describe('undo/redo', () => {
  it('deshace y rehace en orden; un cambio nuevo borra el futuro', () => {
    let h = record(record(emptyHistory<number>(), 1), 2) // estados 1 → 2 → actual 3
    const u = undo(h, 3)!
    expect(u.state).toBe(2)
    const r = redo(u.history, u.state)!
    expect(r.state).toBe(3)
    h = record(u.history, 2) // editar tras deshacer
    expect(h.future).toEqual([])
    expect(undo(emptyHistory<number>(), 0)).toBeNull()
    expect(redo(emptyHistory<number>(), 0)).toBeNull()
  })

  it('limita el tamaño del historial', () => {
    let h = emptyHistory<number>()
    for (let i = 0; i < HISTORY_LIMIT + 10; i++) h = record(h, i)
    expect(h.past).toHaveLength(HISTORY_LIMIT)
    expect(h.past[0]).toBe(10)
  })
})
