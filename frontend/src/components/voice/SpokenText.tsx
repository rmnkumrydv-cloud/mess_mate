import { sentences, type Progress } from '../../hooks/useSpeechSynthesis'

/** A reply that lights up as it is read aloud. `progress` is null when it is not. */
export function SpokenText({ text, progress }: { text: string; progress: Progress | null }) {
  if (!progress) return text
  return sentences(text).map((sentence, index) => {
    const said =
      index < progress.sentence ? sentence.length : index === progress.sentence ? progress.end : 0
    return (
      <span key={index}>
        {sentence.slice(0, said)}
        <span className="opacity-70">{sentence.slice(said)}</span>{' '}
      </span>
    )
  })
}
