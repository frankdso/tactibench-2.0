/**
 * Undo over whole-state snapshots.
 *
 * A scene is small, and snapshots cannot desynchronise from the thing they
 * describe the way a diff log can. Dirtiness is a position relative to the last
 * save, not a flag, so undoing back past a save correctly reads as dirty again.
 */

export interface History<T> {
  current(): T
  push(next: T): void
  undo(): T | null
  redo(): T | null
  canUndo(): boolean
  canRedo(): boolean
  isDirty(): boolean
  markSaved(): void
}

export function createHistory<T>(initial: T): History<T> {
  const states: T[] = [initial]
  let index = 0
  let savedIndex = 0

  return {
    current: () => states[index],
    push(next) {
      // Anything redoable is now a branch nobody asked for.
      states.length = index + 1
      states.push(next)
      index += 1
    },
    undo() {
      if (index === 0) return null
      index -= 1
      return states[index]
    },
    redo() {
      if (index >= states.length - 1) return null
      index += 1
      return states[index]
    },
    canUndo: () => index > 0,
    canRedo: () => index < states.length - 1,
    isDirty: () => index !== savedIndex,
    markSaved() {
      savedIndex = index
    },
  }
}
