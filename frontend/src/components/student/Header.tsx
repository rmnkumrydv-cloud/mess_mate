import type { Copy } from '../../services/copy'
import type { Language } from '../../types/api'
import { ClearIcon, SoundOffIcon, SoundOnIcon } from '../shared/icons'
import { LanguageSwitch } from '../shared/LanguageSwitch'

interface Props {
  copy: Copy
  language: Language
  soundOn: boolean
  canClear: boolean
  onLanguage: (language: Language) => void
  onSound: () => void
  onClear: () => void
}

const ICON_BUTTON =
  'grid size-11 place-items-center rounded-md pt-0 hover:bg-enamel-deep'

export function Header(props: Props) {
  const { copy } = props
  return (
    <header className="flex shrink-0 items-center justify-between gap-2 px-4 py-3 max-[370px]:flex-wrap lg:px-8">
      <h1 className="text-2xl font-extrabold tracking-tight">MessMate</h1>
      <div className="flex items-center gap-1">
        {props.canClear && (
          <button
            type="button"
            onClick={props.onClear}
            aria-label={copy.clear}
            title={copy.clear}
            className={ICON_BUTTON}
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
          className={ICON_BUTTON}
        >
          {props.soundOn ? <SoundOnIcon /> : <SoundOffIcon />}
        </button>
        <LanguageSwitch label={copy.language} language={props.language} onChange={props.onLanguage} />
      </div>
    </header>
  )
}
