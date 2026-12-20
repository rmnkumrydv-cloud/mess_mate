const FLOWERS = Array.from({ length: 34 }, (_, i) => {
  const spread = (i * 0.618034) % 1 // evenly scattered, never in rows
  return {
    left: spread * 100,
    size: 1.1 + ((i * 7) % 5) * 0.32,
    delay: ((i * 13) % 17) * 0.07,
    fall: 2.4 + ((i * 5) % 7) * 0.22,
    drift: (((i * 11) % 9) - 4) * 1.1,
    orange: i % 3 !== 0,
  }
})

/** Flowers for good news. Falls once, behind the words, then is gone. */
export function Marigolds() {
  return (
    <div aria-hidden="true" data-testid="marigolds" className="pointer-events-none fixed inset-0 -z-1 overflow-hidden">
      {FLOWERS.map((f, i) => (
        <span
          key={i}
          className={`marigold ${f.orange ? 'marigold-orange' : ''}`}
          style={{
            left: `${f.left}%`,
            width: `${f.size}rem`,
            animationDuration: `${f.fall}s`,
            animationDelay: `${f.delay}s`,
            ['--drift' as string]: `${f.drift}rem`,
          }}
        />
      ))}
    </div>
  )
}
