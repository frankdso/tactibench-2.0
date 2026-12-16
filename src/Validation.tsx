// The validation report, as written by `python -m tactibench reports` to results/validation_report.json.

import { Doc, Missing, type Section } from './Doc'

interface Report {
  name: string
  sections: Section[]
}

const files = import.meta.glob<Report>('../results/validation_report.json', { eager: true, import: 'default' })
export const report: Report | undefined = Object.values(files)[0]

export default function Validation() {
  if (!report) return <Missing what="validation report" command="python -m tactibench reports" />
  return (
    <Doc
      title="Validation report"
      intro="What the checker catches, whether each entry’s text and sketch line up, and how far along our reviews are."
      sections={report.sections}
    />
  )
}
