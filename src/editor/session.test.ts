import { describe, expect, it } from 'vitest'
import { createSession } from './session'
import type { EditableScene } from './scene'
import type { WriteResult } from './save'

const sketch = (): EditableScene => ({
  markers: [{ marker_id: 'a', team: 'us', at: { x: 0.5, y: 0.5 } }],
  arrows: [],
  zones: [],
  caption: null,
})

const writes = (shas: string[]) => {
  const sent: (string | null)[] = []
  let n = 0
  const save = async (
    _sketch: EditableScene,
    expectSha: string | null,
  ): Promise<WriteResult> => {
    sent.push(expectSha)
    return {
      ok: true,
      stale: false,
      demoted: false,
      entryFindings: [],
      corpusFindings: [],
      sketchSha: shas[n++],
    }
  }
  return { sent, save }
}

describe('createSession', () => {
  it('sends the sha it was opened with', async () => {
    const { sent, save } = writes(['after-1'])
    const session = createSession(sketch(), 'from-disk', save)
    session.apply({ ...session.scene(), caption: 'x' }, true)
    await session.save()
    expect(sent).toEqual(['from-disk'])
  })

  it('sends the sha the previous save returned', async () => {
    const { sent, save } = writes(['after-1', 'after-2'])
    const session = createSession(sketch(), 'from-disk', save)
    session.apply({ ...session.scene(), caption: 'one' }, true)
    await session.save()
    session.apply({ ...session.scene(), caption: 'two' }, true)
    await session.save()
    expect(sent).toEqual(['from-disk', 'after-1'])
  })

  it('is clean after a successful save', async () => {
    const { save } = writes(['after-1'])
    const session = createSession(sketch(), null, save)
    session.apply({ ...session.scene(), caption: 'x' }, true)
    expect(session.isDirty()).toBe(true)
    await session.save()
    expect(session.isDirty()).toBe(false)
    expect(session.state()).toBe('clean')
  })

  it('stays dirty and reports failed when the save did not happen', async () => {
    const failed: WriteResult = {
      ok: false,
      stale: false,
      demoted: false,
      entryFindings: [{ severity: 'error', where: 'x', message: 'nope' }],
      corpusFindings: [],
      sketchSha: '',
    }
    const session = createSession(sketch(), null, async () => failed)
    session.apply({ ...session.scene(), caption: 'x' }, true)
    await session.save()
    expect(session.state()).toBe('failed')
    expect(session.isDirty()).toBe(true)
  })

  it('keeps the sha it had when a save fails, so a retry is not treated as stale', async () => {
    const sent: (string | null)[] = []
    const outcomes: boolean[] = [false, true]
    const session = createSession(sketch(), 'from-disk', async (_s, sha) => {
      sent.push(sha)
      const ok = outcomes.shift() ?? true
      return {
        ok,
        stale: false,
        demoted: false,
        entryFindings: ok ? [] : [{ severity: 'error' as const, where: 'x', message: 'no' }],
        corpusFindings: [],
        sketchSha: ok ? 'after-retry' : '',
      }
    })
    session.apply({ ...session.scene(), caption: 'x' }, true)
    await session.save() // fails: the file did not change
    await session.save() // retry must still claim the version it opened
    expect(sent).toEqual(['from-disk', 'from-disk'])
  })

  it('marks dirty on an uncommitted change, so a drag in flight counts', () => {
    const session = createSession(sketch(), null, async () => {
      throw new Error('not reached')
    })
    session.apply({ ...session.scene(), caption: 'x' }, false)
    expect(session.isDirty()).toBe(true)
    expect(session.canUndo()).toBe(false)
  })

  it('notifies a subscriber on every change', () => {
    let ticks = 0
    const session = createSession(sketch(), null, async () => {
      throw new Error('not reached')
    })
    session.subscribe(() => (ticks += 1))
    session.apply({ ...session.scene(), caption: 'x' }, true)
    session.undo()
    expect(ticks).toBe(2)
  })
})
