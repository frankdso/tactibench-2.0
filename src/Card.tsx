// The benchmark card, as written by `python -m tactibench card` to results/benchmark_card.json.

const files = import.meta.glob<BenchmarkCard>('../results/benchmark_card.json', { eager: true, import: 'default' })
export const card: BenchmarkCard | undefined = Object.values(files)[0]

type Value = string | number | null

export interface CardSection {
  id: string
  title: string
  facts?: [string, string][]
  paragraphs?: string[]
  lists?: { title: string | null; items: string[] }[]
  table?: { columns: string[]; rows: Value[][] }
}

export interface BenchmarkCard {
  name: string
  summary: string
  authors: string[]
  made_for: string
  repository: string
  status: string
  sections: CardSection[]
}

const numeric = (rows: Value[][], j: number) => rows.every((r) => typeof r[j] === 'number')

function Section({ s }: { s: CardSection }) {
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

export default function Card() {
  if (!card) {
    return (
      <main className="card-page">
        <h1 className="entry-title display">No benchmark card yet</h1>
        <p className="note">
          Run <code>python -m tactibench card</code>, then reload.
        </p>
      </main>
    )
  }

  return (
    <main className="card-page">
      <nav className="card-contents" aria-label="Card sections">
        {card.sections.map((s) => (
          <a key={s.id} href={`#card-${s.id}`}>
            {s.title}
          </a>
        ))}
      </nav>
      <article className="card-body">
        <header className="card-head">
          <h1 className="entry-title display">{card.name} benchmark card</h1>
          <p className="card-summary">{card.summary}</p>
          <p className="card-meta">
            {card.authors.join(' and ')}, {card.made_for}. Status: {card.status}.{' '}
            <a href={card.repository}>Repository</a>
          </p>
        </header>
        {card.sections.map((s) => (
          <Section key={s.id} s={s} />
        ))}
      </article>
    </main>
  )
}
