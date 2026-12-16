/**
 * Fields that only make sense next to the picture.
 *
 * Everything here is per-element: a shirt number, which role a token plays,
 * which way an arrow points. The entry's prose stays in a text editor.
 */

import type { LoadedEntry } from '../corpus'
import { NO_PARTICIPANT, participantOptions } from './participants'
import type { EditableScene, Selection } from './scene'

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
    </label>
  )
}

export default function SelectionInspector({
  entry,
  scene,
  selection,
  onChange,
  onCaption,
}: {
  entry: LoadedEntry
  scene: EditableScene
  selection: Selection | null
  onChange: (selection: Selection, patch: Record<string, unknown>) => void
  onCaption: (caption: string) => void
}) {
  const caption = (
    <Field label="Caption">
      <textarea
        rows={3}
        value={scene.caption ?? ''}
        placeholder="One sentence on what the sketch shows."
        onChange={(e) => onCaption(e.target.value)}
      />
    </Field>
  )

  if (!selection) {
    return (
      <div className="selection">
        <p className="note">Nothing selected. Click something on the pitch.</p>
        {caption}
      </div>
    )
  }

  if (selection.kind === 'marker') {
    const marker = scene.markers.find((m) => m.marker_id === selection.id)
    if (!marker) return null
    return (
      <div className="selection">
        <p className="selection-id">{marker.team === 'ball' ? 'Ball' : 'Player'}</p>
        <Field label="Side">
          <select
            value={marker.team}
            onChange={(e) =>
              onChange(
                selection,
                // The ball wears no number and plays no role. Leaving either
                // behind makes the entry unsaveable with the offending field
                // hidden, so the author cannot see what to clear.
                e.target.value === 'ball'
                  ? { team: 'ball', number: null, participant: null }
                  : { team: e.target.value },
              )
            }
          >
            <option value="us">Our team</option>
            <option value="opponent">Opponent</option>
            <option value="ball">Ball</option>
          </select>
        </Field>
        {marker.team !== 'ball' && (
          <>
            <Field label="Shirt">
              <input
                type="number"
                min={1}
                max={99}
                value={marker.number ?? ''}
                onChange={(e) =>
                  onChange(selection, {
                    number: e.target.value === '' ? null : Number(e.target.value),
                  })
                }
              />
            </Field>
            <Field label="Role">
              <select
                value={marker.participant ?? NO_PARTICIPANT}
                onChange={(e) =>
                  onChange(selection, {
                    participant: e.target.value === NO_PARTICIPANT ? null : e.target.value,
                  })
                }
              >
                {participantOptions(entry).map((name) => (
                  <option key={name || 'none'} value={name}>
                    {name ? name.replace(/_/g, ' ') : 'No role'}
                  </option>
                ))}
              </select>
            </Field>
          </>
        )}
        <Field label="Label">
          <input
            value={marker.label ?? ''}
            placeholder="Optional"
            onChange={(e) =>
              onChange(selection, { label: e.target.value || null })
            }
          />
        </Field>
        {caption}
      </div>
    )
  }

  if (selection.kind === 'arrow') {
    const arrow = scene.arrows.find((a) => a.arrow_id === selection.id)
    if (!arrow) return null
    return (
      <div className="selection">
        <p className="selection-id">{arrow.kind === 'pass' ? 'Pass' : 'Run'}</p>
        <Field label="Kind">
          <select
            value={arrow.kind}
            onChange={(e) => onChange(selection, { kind: e.target.value })}
          >
            <option value="movement">Run</option>
            <option value="pass">Pass</option>
          </select>
        </Field>
        <Field label="Order">
          <input
            type="number"
            min={1}
            value={arrow.order ?? ''}
            onChange={(e) =>
              onChange(selection, {
                order: e.target.value === '' ? null : Number(e.target.value),
              })
            }
          />
        </Field>
        <p className="note">
          {arrow.marker_id
            ? 'Starts at a player and moves with them.'
            : 'Not attached to a player.'}
        </p>
        <p className="note">
          Arrows that happen at the same time get the same number.
        </p>
        {caption}
      </div>
    )
  }

  const zone = scene.zones.find((z) => z.zone_id === selection.id)
  if (!zone) return null
  return (
    <div className="selection">
      <p className="selection-id">Area</p>
      <Field label="Label">
        <input
          value={zone.label}
          onChange={(e) => onChange(selection, { label: e.target.value })}
        />
      </Field>
      {caption}
    </div>
  )
}
