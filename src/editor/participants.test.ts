import { describe, expect, it } from 'vitest'
import type { LoadedEntry } from '../corpus'
import { NO_PARTICIPANT, participantOptions } from './participants'

const entry = (names: string[]) =>
  ({
    definition: {
      participants: names.map((name) => ({
        name,
        team: 'us',
        cardinality: '1',
        description: 'x',
      })),
    },
  }) as unknown as LoadedEntry

describe('participantOptions', () => {
  it('offers exactly the roles the definition declares', () => {
    const options = participantOptions(entry(['presser', 'regainer']))
    expect(options.filter((o) => o !== NO_PARTICIPANT)).toEqual(['presser', 'regainer'])
  })

  it('offers none first so a marker can be unbound', () => {
    expect(participantOptions(entry(['presser']))[0]).toBe(NO_PARTICIPANT)
  })

  it('offers only none when the definition declares no roles', () => {
    expect(participantOptions(entry([]))).toEqual([NO_PARTICIPANT])
  })

  it('does not invent a role the definition never declared', () => {
    // The schema rejects a marker bound to an undeclared role, so offering one
    // in a dropdown would invite the error rather than prevent it.
    expect(participantOptions(entry(['presser']))).not.toContain('regainer')
  })
})
