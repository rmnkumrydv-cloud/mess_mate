import type { Language } from '../../types/api'

const LANGUAGES: [Language, string][] = [
  ['hi-IN', 'हिन्दी'],
  ['en-IN', 'English'],
]

interface Props {
  label: string
  language: Language
  onChange: (language: Language) => void
}

/** For enamel backgrounds. */
export function LanguageSwitch({ label, language, onChange }: Props) {
  return (
    <div
      role="group"
      aria-label={label}
      className="flex overflow-hidden rounded-md border border-enamel-soft"
    >
      {LANGUAGES.map(([code, name]) => (
        <button
          key={code}
          type="button"
          lang={code}
          aria-pressed={language === code}
          onClick={() => onChange(code)}
          className="min-h-11 px-3 focus-visible:-outline-offset-4 aria-pressed:bg-white aria-pressed:text-enamel"
        >
          {name}
        </button>
      ))}
    </div>
  )
}
