import type { ReactNode } from 'react'

// A generated document (benchmark card, validation report): sections of facts, paragraphs, lists and tables.

type Value = string | number | null

export interface Section {
  id: string
  title: string
  facts?: [string, string][]
  paragraphs?: string[]
  lists?: { title: string | null; items: string[] }[]
  table?: { columns: string[]; rows: Value[][] }
}

const numeric = (rows: Value[][], j: number) => rows.every((r) => typeof r[j] === 'number')

export function DocSection({ s }: { s: Section }) {
  return (
    <section id={`card-${s.id}`} className="card-section" aria-labelledby={`card-${s.id}-title`}>
      <h2 id={`card-${s.id}-title`}>{s.title}</h2>
      {s.facts && (
        <dl className="card-facts">
          {s.facts.map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
      )}
      {s.paragraphs?.map((p) => (
        <p key={p}>{p}</p>
      ))}
      {s.lists?.map((list, i) => (
        <div key={i}>
          {list.title && <h3>{list.title}</h3>}
          <ul>
            {list.items.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>
      ))}
      {s.table && (
        <div className="card-table">
          <table>
            <thead>
              <tr>
                {s.table.columns.map((c, j) => (
                  <th key={c} scope="col" className={numeric(s.table!.rows, j) ? 'num' : undefined}>
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {s.table.rows.map((row, i) => (
                <tr key={i}>
                  {row.map((cell, j) => (
                    <td key={j} className={typeof cell === 'number' ? 'num' : undefined}>
                      {s.id === 'reproduce' && j === 0 ? <code>{cell}</code> : cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export function Doc({ title, intro, meta, sections, footer }: {
  title: string
  intro?: string
  meta?: ReactNode
  sections: Section[]
  footer?: ReactNode
}) {
  return (
    <main className="card-page">
      <nav className="card-contents" aria-label="Sections">
        {sections.map((s) => (
          <a key={s.id} href={`#card-${s.id}`}>
            {s.title}
          </a>
        ))}
      </nav>
      <article className="card-body">
        <header className="card-head">
          <h1 className="entry-title display">{title}</h1>
          {intro && <p className="card-summary">{intro}</p>}
          {meta && <p className="card-meta">{meta}</p>}
        </header>
        {sections.map((s) => (
          <DocSection key={s.id} s={s} />
        ))}
        {footer}
      </article>
    </main>
  )
}

export function Missing({ what, command }: { what: string; command: string }) {
  return (
    <main className="card-page">
      <div className="card-body">
        <h1 className="entry-title display">No {what} yet</h1>
        <p className="note">
          Run <code>{command}</code>, then reload.
        </p>
      </div>
    </main>
  )
}
