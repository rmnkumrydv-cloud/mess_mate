import { useLayoutEffect, useRef } from 'react'

/** The newest value, for callbacks that run long after the render that made them.
 *  Speech events arrive seconds later and must not act on old state. */
export function useLatest<T>(value: T) {
  const ref = useRef(value)
  useLayoutEffect(() => {
    ref.current = value
  })
  return ref
}
