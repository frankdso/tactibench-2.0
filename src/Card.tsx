// The benchmark card, as written by `python -m tactibench card` to results/benchmark_card.json.

import DataCredit from './DataCredit'
import { Doc, Missing, type Section } from './Doc'

const files = import.meta.glob<BenchmarkCard>('../results/benchmark_card.json', { eager: true, import: 'default' })
export const card: BenchmarkCard | undefined = Object.values(files)[0]

export type CardSection = Section

export interface BenchmarkCard {
  name: string
  summary: string
  authors: string[]
  made_for: string
  repository: string
  sections: Section[]
}

export default function Card() {
  if (!card) return <Missing what="benchmark card" command="python -m tactibench card" />
  return (
    <Doc
      title={`${card.name} benchmark card`}
      intro={card.summary}
      meta={
        <>
          {card.authors.join(' and ')}, {card.made_for}.{' '}
          <a href={card.repository}>Repository</a>
        </>
      }
      sections={card.sections}
      footer={<DataCredit />}
    />
  )
}
