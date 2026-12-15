/**
 * The roles a marker may be bound to.
 *
 * Taken from the entry's own definition rather than typed freehand: the schema
 * rejects a marker bound to a role the definition does not declare, so a free
 * text field would invite exactly the error the dropdown prevents.
 */

import type { LoadedEntry } from '../corpus'

/** Sentinel for "this token is not one of the declared roles." */
export const NO_PARTICIPANT = ''

export function participantOptions(entry: LoadedEntry): string[] {
  return [NO_PARTICIPANT, ...entry.definition.participants.map((p) => p.name)]
}
