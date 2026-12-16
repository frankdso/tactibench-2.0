import { downloadSvg, type SvgScene } from './sketchSvg'

export default function ExportSvg({ scene, id, title }: { scene: SvgScene; id: string; title: string }) {
  return (
    <div className="export-svg">
      <span>Export SVG</span>
      <button type="button" onClick={() => downloadSvg(scene, id, title, 'dark')}>
        Dark
      </button>
      <button type="button" onClick={() => downloadSvg(scene, id, title, 'print')}>
        Print
      </button>
    </div>
  )
}
