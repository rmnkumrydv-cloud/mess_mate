import type { ReactNode } from 'react'

interface Props {
  label: string
  onPress: () => void
  pressed?: boolean
  disabled?: boolean
  children: ReactNode
}

/** The small controls either side of the bowl. Always labelled, never icon only. */
export function SideButton({ label, onPress, pressed, disabled, children }: Props) {
  return (
    <button
      type="button"
      onClick={onPress}
      aria-pressed={pressed}
      disabled={disabled}
      className="group flex w-18 shrink-0 flex-col items-center gap-1 rounded-md pt-0 text-sm leading-tight text-balance disabled:opacity-50"
    >
      <span className="grid size-13 place-items-center rounded-full border border-enamel-soft group-hover:bg-enamel-deep group-aria-pressed:bg-white group-aria-pressed:text-enamel">
        {children}
      </span>
      {label}
    </button>
  )
}
