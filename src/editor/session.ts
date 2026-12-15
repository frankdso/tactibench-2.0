/**
 * One editing session over one entry's sketch.
 *
 * Deliberately free of React. The rules that matter here — which version a
 * save claims to be overwriting, when unsaved work may be discarded, when the
 * UI may say "Saved" — are the ones that failed review, and they are far
 * easier to test as plain functions than through a rendered component.
 * `useEditor` is a thin wrapper that re-renders when this notifies.
 */

import { createHistory } from './history'
import type { WriteResult } from './save'
import type { EditableScene } from './scene'

export type SaveState = 'clean' | 'dirty' | 'saving' | 'failed'

export type SaveFn = (
  sketch: EditableScene,
  expectSha: string | null,
) => Promise<WriteResult>

export interface Session {
  scene(): EditableScene
  state(): SaveState
  result(): WriteResult | null
  isDirty(): boolean
  canUndo(): boolean
  canRedo(): boolean
  apply(next: EditableScene, commit: boolean): void
  undo(): void
  redo(): void
  save(): Promise<WriteResult>
  subscribe(listener: () => void): () => void
}

export function createSession(
  sketch: EditableScene,
  initialSha: string | null,
  saveFn: SaveFn,
): Session {
  const history = createHistory<EditableScene>(sketch)
  let scene = sketch
  let state: SaveState = 'clean'
  let result: WriteResult | null = null

  // The version this session believes is on disk. Seeded from the load so the
  // very first save can already prove what it is overwriting.
  let sha: string | null = initialSha

  const listeners = new Set<() => void>()
  const changed = () => listeners.forEach((l) => l())

  return {
    scene: () => scene,
    state: () => state,
    result: () => result,
    // `state` covers a drag in flight, which has not reached history yet.
    isDirty: () => history.isDirty() || state === 'dirty' || state === 'failed',
    canUndo: () => history.canUndo(),
    canRedo: () => history.canRedo(),

    apply(next, commit) {
      scene = next
      // Drags fire continuously; only the end of a gesture is an undo step.
      if (commit) history.push(next)
      state = 'dirty'
      changed()
    },

    undo() {
      const next = history.undo()
      if (!next) return
      scene = next
      state = history.isDirty() ? 'dirty' : 'clean'
      changed()
    },

    redo() {
      const next = history.redo()
      if (!next) return
      scene = next
      state = history.isDirty() ? 'dirty' : 'clean'
      changed()
    },

    async save() {
      state = 'saving'
      changed()
      const outcome = await saveFn(scene, sha)
      result = outcome
      if (outcome.ok) {
        sha = outcome.sketchSha
        history.markSaved()
        state = 'clean'
      } else {
        // The file did not change, so the sha still describes what is on disk
        // and the entry stays visibly dirty. Advancing either would turn a
        // failed save into a silent one.
        state = 'failed'
      }
      changed()
      return outcome
    },

    subscribe(listener) {
      listeners.add(listener)
      return () => listeners.delete(listener)
    },
  }
}
