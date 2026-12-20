import { formatDay, type Copy } from '../../services/copy'
import type { ComplaintDraft, Language, SuggestionDraft } from '../../types/api'

interface Props {
  draft: ComplaintDraft | SuggestionDraft
  /** Only the newest draft can be answered. Older ones stay as a record. */
  active: boolean
  disabled: boolean
  copy: Copy
  language: Language
  onAnswer: (message: string) => void
}

/** What is about to be saved, before it is saved. The buttons send a plain yes or no
 *  through the same chat endpoint as speech, so there is one path to a real ticket. */
export function DraftCard({ draft, active, disabled, copy, language, onAnswer }: Props) {
  const isComplaint = 'category' in draft
  return (
    <section
      aria-label={copy.notSubmitted}
      className="max-w-md border-2 border-dashed border-coupon-line bg-white px-5 py-4"
    >
      <p className="text-sm text-ink-soft">{copy.notSubmitted}</p>
      <p className="text-lg leading-snug font-semibold">
        {isComplaint ? draft.description : draft.suggestion}
      </p>
      {isComplaint && (
        <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-2">
          {(
            [
              [copy.category, copy.categories[draft.category]],
              [copy.priority, copy.priorities[draft.priority]],
              [copy.when, formatDay(draft.incident_date, language)],
              ...(draft.meal_type ? [[copy.meal, copy.meals[draft.meal_type]]] : []),
            ] as [string, string][]
          ).map(([label, value]) => (
            <div key={label}>
              <dt className="text-sm leading-tight text-ink-soft">{label}</dt>
              <dd className="leading-snug">{value}</dd>
            </div>
          ))}
        </dl>
      )}
      {active && (
        <>
          <div className="mt-4 flex flex-wrap gap-3">
            <button
              type="button"
              disabled={disabled}
              onClick={() => onAnswer(copy.submitMessage)}
              className="min-h-11 rounded-md bg-enamel px-5 font-semibold text-white hover:bg-enamel-deep disabled:opacity-60"
            >
              {copy.submit}
            </button>
            <button
              type="button"
              disabled={disabled}
              onClick={() => onAnswer(copy.discardMessage)}
              className="min-h-11 rounded-md border border-ink-soft px-5 font-semibold hover:bg-wall disabled:opacity-60"
            >
              {copy.discard}
            </button>
          </div>
          <p className="mt-2 text-sm text-ink-soft">{copy.draftHint}</p>
        </>
      )}
    </section>
  )
}
