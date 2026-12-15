import { describe, expect, it } from 'vitest'
import { createHistory } from './history'

describe('createHistory', () => {
  it('starts clean and cannot undo', () => {
    const h = createHistory({ n: 0 })
    expect(h.isDirty()).toBe(false)
    expect(h.canUndo()).toBe(false)
  })

  it('undo returns the previous state', () => {
    const h = createHistory({ n: 0 })
    h.push({ n: 1 })
    h.push({ n: 2 })
    expect(h.undo()).toEqual({ n: 1 })
    expect(h.current()).toEqual({ n: 1 })
  })

  it('redo replays what undo took back', () => {
    const h = createHistory({ n: 0 })
    h.push({ n: 1 })
    h.undo()
    expect(h.redo()).toEqual({ n: 1 })
  })

  it('drops redo once a new edit is pushed', () => {
    const h = createHistory({ n: 0 })
    h.push({ n: 1 })
    h.undo()
    h.push({ n: 9 })
    expect(h.canRedo()).toBe(false)
  })

  it('is dirty after an edit and clean after markSaved', () => {
    const h = createHistory({ n: 0 })
    h.push({ n: 1 })
    expect(h.isDirty()).toBe(true)
    h.markSaved()
    expect(h.isDirty()).toBe(false)
  })

  it('is dirty again when undone back past the saved point', () => {
    const h = createHistory({ n: 0 })
    h.push({ n: 1 })
    h.markSaved()
    h.undo()
    expect(h.isDirty()).toBe(true)
  })
})
