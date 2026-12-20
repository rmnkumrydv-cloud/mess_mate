import { copyFor, formatDay } from '../../services/copy'
import type { Language, SafetyAlert } from '../../types/api'

interface Props {
  alerts: SafetyAlert[]
  language: Language
  /** Just the headline, for when the screen is needed for something else. */
  short?: boolean
}

export function SafetyAlerts({ alerts, language, short = false }: Props) {
  const copy = copyFor(language)
  return alerts.map((alert) => (
    <section
      key={alert.incident_date + alert.meal_type}
      role="alert"
      className={`rounded-lg bg-white px-5 text-mirchi ${
        short ? 'border-2 border-mirchi py-2' : 'mb-6 border-4 border-mirchi py-4'
      }`}
    >
      <h2 className={`leading-snug font-bold ${short ? 'text-base' : 'text-xl'}`}>
        {language === 'hi-IN'
          ? `${alert.people} लोगों ने ${copy.meals[alert.meal_type]} में असुरक्षित खाना बताया`
          : `${alert.people} people reported unsafe food at ${copy.meals[alert.meal_type].toLowerCase()}`}
      </h2>
      {!short && <Details alert={alert} language={language} />}
    </section>
  ))
}

function Details({ alert, language }: { alert: SafetyAlert; language: Language }) {
  return (
    <>
      <p>{[formatDay(alert.incident_date, language), ...alert.dishes].join(', ')}</p>
      <ul className="mt-2">
        {alert.quotes.map((quote) => (
          <li key={quote}>“{quote}”</li>
        ))}
      </ul>
      <p className="mt-2 font-semibold">
        {language === 'hi-IN'
          ? 'यह खाना परोसना रोकें और जाँच करें। MessMate ने किसी को खबर नहीं दी है।'
          : 'Stop serving it and check. MessMate has not told anyone else.'}
      </p>
    </>
  )
}
