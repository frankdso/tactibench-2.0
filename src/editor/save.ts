/**
 * Saving a sketch.
 *
 * There is no backend yet, so every save reports failure rather than
 * pretending to succeed: the one thing the editor must never do is show a
 * save as succeeded when nothing was stored. Wire a real backend in here.
 */

export interface Finding {
  severity: 'error' | 'warning'
  where: string
  message: string
}

export interface WriteResult {
  ok: boolean
  /** The stored copy changed since it was loaded; nothing was written. */
  stale: boolean
  /** The entry was sent back to draft because it was reviewed or frozen. */
  demoted: boolean
  entryFindings: Finding[]
  corpusFindings: Finding[]
  sketchSha: string
}

export async function saveSketch(
  _patternId: string,
  _sketch: unknown,
  _expectSha: string | null,
): Promise<WriteResult> {
  return {
    ok: false,
    stale: false,
    demoted: false,
    entryFindings: [
      {
        severity: 'error',
        where: 'save',
        message: 'Saving is not wired up yet. Edits live in this tab only.',
      },
    ],
    corpusFindings: [],
    sketchSha: '',
  }
}
