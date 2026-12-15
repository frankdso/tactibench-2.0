/**
 * React's view of an editing session.
 *
 * The session itself is plain TypeScript in `session.ts`, so the rules about
 * saving and dirtiness are tested without a browser. This only subscribes.
 */

import { useCallback, useMemo, useSyncExternalStore } from 'react'
import type { LoadedEntry } from '../corpus'
import { saveSketch } from './save'
import { createSession, type SaveState } from './session'
import type { EditableScene, Selection } from './scene'
import { updateElement } from './scene'

export type { SaveState }

export function useEditor(entry: LoadedEntry, loadedSha: string | null) {
  // Keyed on the entry's id alone. Keying on `entry.sketch` meant a corpus
  // refresh — which rebuilds every entry object — threw away the author's
  // unsaved scene, undo stack and sha, and then reported "Saved".
  const session = useMemo(
    () =>
      createSession(entry.sketch, loadedSha, (sketch, expectSha) =>
        saveSketch(entry.pattern_id, sketch, expectSha),
      ),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [entry.pattern_id],
  )

  const subscribe = useCallback(
    (listener: () => void) => session.subscribe(listener),
    [session],
  )
  const scene = useSyncExternalStore(subscribe, session.scene)
  const state = useSyncExternalStore(subscribe, session.state)
  const result = useSyncExternalStore(subscribe, session.result)
  const isDirty = useSyncExternalStore(subscribe, session.isDirty)
  const canUndo = useSyncExternalStore(subscribe, session.canUndo)
  const canRedo = useSyncExternalStore(subscribe, session.canRedo)

  const patch = useCallback(
    (target: Selection, fields: Record<string, unknown>) =>
      session.apply(updateElement(session.scene(), target, fields), true),
    [session],
  )

  return {
    scene,
    state,
    result,
    isDirty,
    canUndo,
    canRedo,
    apply: useCallback(
      (next: EditableScene, commit: boolean) => session.apply(next, commit),
      [session],
    ),
    patch,
    undo: useCallback(() => session.undo(), [session]),
    redo: useCallback(() => session.redo(), [session]),
    save: useCallback(() => session.save(), [session]),
  }
}
