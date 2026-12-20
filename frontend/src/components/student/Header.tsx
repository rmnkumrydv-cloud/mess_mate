import type { Copy } from '../../services/copy'
import type { Language } from '../../types/api'
import { ClearIcon, SoundOffIcon, SoundOnIcon } from '../shared/icons'

interface Props {
  copy: Copy
  language: Language
  soundOn: boolean
  canClear: boolean
  onLanguage: (language: Language) => void
  onSound: () => void
  onClear: () => void
}

const LANGUAGES: [Language, string][] = [
  ['hi-IN', 'हिन्दी'],
  ['en-IN', 'English'],
]

export function Header(props: Props) {
  const { copy } = props
  return (
    <header className="mx-auto flex w-full max-w-2xl shrink-0 items-center justify-between gap-2 px-4 py-3 max-[370px]:flex-wrap">
      <h1 className="text-2xl font-extrabold tracking-tight text-enamel">MessMate</h1>
      <div className="flex items-center gap-1">
        {props.canClear && (
          <button
            type="button"
            onClick={props.onClear}
            aria-label={copy.clear}
            title={copy.clear}
            className="grid size-11 place-items-center rounded-md pt-0 hover:bg-wall-line"
          >
            <ClearIcon />
          </button>
        )}
        <button
          type="button"
          onClick={props.onSound}
          aria-pressed={props.soundOn}
          aria-label={props.soundOn ? copy.soundOn : copy.soundOff}
          title={props.soundOn ? copy.soundOn : copy.soundOff}
          className="grid size-11 place-items-center rounded-md pt-0 hover:bg-wall-line"
        >
          {props.soundOn ? <SoundOnIcon /> : <SoundOffIcon />}
        </button>
        <div
          role="group"
          aria-label={copy.language}
          className="flex overflow-hidden rounded-md border border-enamel"
        >
          {LANGUAGES.map(([code, name]) => (
            <button
              key={code}
              type="button"
              lang={code}
              aria-pressed={props.language === code}
              onClick={() => props.onLanguage(code)}
              className="min-h-11 px-3 focus-visible:-outline-offset-4 aria-pressed:bg-enamel aria-pressed:text-white"
            >
              {name}
            </button>
          ))}
        </div>
      </div>
    </header>
  )
}
