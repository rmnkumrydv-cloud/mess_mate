interface Props {
  words: string
  placeholder: string
  /** Set while the words wait to be sent. */
  onFix?: () => void
  fixLabel: string
}

/** What the mic is hearing, large enough to check at arm's length. */
export function LiveWords({ words, placeholder, onFix, fixLabel }: Props) {
  return (
    <div className="flex flex-col items-end gap-2">
      <p
        data-testid="live-words"
        className={`max-w-[22ch] text-right text-[clamp(1.75rem,7.5vw,2.75rem)] leading-tight font-semibold text-balance break-words ${
          words ? 'text-haldi' : 'text-enamel-soft'
        }`}
      >
        {words || placeholder}
      </p>
      {onFix && (
        <button
          type="button"
          onClick={onFix}
          className="min-h-11 rounded-md border border-enamel-soft px-4 font-semibold hover:bg-enamel-deep"
        >
          {fixLabel}
        </button>
      )}
    </div>
  )
}
