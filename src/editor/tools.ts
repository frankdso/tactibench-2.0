/**
 * The tool vocabulary.
 *
 * Its own module because both the pitch (Task 7) and the toolbar (Task 8) need
 * the type, and the pitch is built first.
 *
 * Deliberately short. The sketch format has exactly two arrow kinds and three
 * element types, and a tool per thing you can place keeps the mapping obvious.
 */

export type Tool = 'select' | 'player' | 'ball' | 'arrow' | 'zone' | 'delete'

export interface ToolSpec {
  tool: Tool
  label: string
  /** Single key, no modifier: these are used constantly while drawing. */
  shortcut: string
  hint: string
}

export const TOOLS: ToolSpec[] = [
  { tool: 'select', label: 'Select', shortcut: 'v', hint: 'Drag tokens and arrow ends' },
  { tool: 'player', label: 'Player', shortcut: 'p', hint: 'Click to place a player' },
  { tool: 'ball', label: 'Ball', shortcut: 'b', hint: 'Click to place the ball' },
  { tool: 'arrow', label: 'Arrow', shortcut: 'a', hint: 'Drag from a player to draw a run' },
  { tool: 'zone', label: 'Zone', shortcut: 'z', hint: 'Drag out an area' },
  { tool: 'delete', label: 'Delete', shortcut: 'x', hint: 'Click something to remove it' },
]
