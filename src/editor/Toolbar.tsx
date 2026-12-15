/**
 * Tool selection and history controls.
 *
 * Kept quiet on purpose: the pitch is what the author is looking at, and a
 * toolbar that competes with it for attention is a toolbar in the way.
 */

import { useEffect } from 'react'
import { TOOLS, type Tool } from './tools'

export type { Tool }

export default function Toolbar({
  tool,
  onTool,
  canUndo,
  canRedo,
  onUndo,
  onRedo,
}: {
  tool: Tool
  onTool: (tool: Tool) => void
  canUndo: boolean
  canRedo: boolean
  onUndo: () => void
  onRedo: () => void
}) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null
      // Never steal a key from someone typing a caption or a label.
      if (target && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) return

      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'z') {
        event.preventDefault()
        if (event.shiftKey) onRedo()
        else onUndo()
        return
      }
      if (event.metaKey || event.ctrlKey || event.altKey) return

      if (event.key === 'Escape') return onTool('select')
      const match = TOOLS.find((t) => t.shortcut === event.key.toLowerCase())
      if (match) {
        event.preventDefault()
        onTool(match.tool)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onTool, onUndo, onRedo])

  const active = TOOLS.find((t) => t.tool === tool)

  return (
    <div className="toolbar">
      <div className="toolbar-tools" role="toolbar" aria-label="Sketch tools">
        {TOOLS.map((spec) => (
          <button
            key={spec.tool}
            type="button"
            aria-pressed={spec.tool === tool}
            title={`${spec.hint} (${spec.shortcut})`}
            onClick={() => onTool(spec.tool)}
          >
            {spec.label}
          </button>
        ))}
      </div>
      <div className="toolbar-history">
        <button type="button" onClick={onUndo} disabled={!canUndo} title="Undo (cmd+Z)">
          Undo
        </button>
        <button
          type="button"
          onClick={onRedo}
          disabled={!canRedo}
          title="Redo (cmd+shift+Z)"
        >
          Redo
        </button>
      </div>
      {active && <p className="toolbar-hint">{active.hint}</p>}
    </div>
  )
}
