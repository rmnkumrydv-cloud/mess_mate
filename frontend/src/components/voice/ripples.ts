/**
 * The surface of a bowl of dal, or whatever is on the menu, seen from above.
 *
 * Two grids of heights are enough for convincing waves: each new height is the average
 * of its neighbours minus where the surface was one step ago, times a little less than
 * one so the waves die down. Everything else here is colour.
 */

const DAMPING = 0.972

export class Ripples {
  readonly size: number
  private now: Float32Array
  private before: Float32Array
  /** Distance from the centre, 0 to 1. Above 1 is outside the bowl. */
  private distance: Float32Array

  constructor(size = 150) {
    this.size = size
    this.now = new Float32Array(size * size)
    this.before = new Float32Array(size * size)
    this.distance = new Float32Array(size * size)
    const middle = (size - 1) / 2
    for (let y = 0; y < size; y++)
      for (let x = 0; x < size; x++)
        this.distance[y * size + x] = Math.hypot(x - middle, y - middle) / (middle - 1)
  }

  /** Something lands on the surface. Positions run from 0 to 1 across the bowl. */
  drop(atX: number, atY: number, strength: number, radius = 5) {
    const { size, now, distance } = this
    const cx = atX * size
    const cy = atY * size
    for (let y = Math.max(1, Math.floor(cy - radius)); y <= Math.min(size - 2, cy + radius); y++)
      for (let x = Math.max(1, Math.floor(cx - radius)); x <= Math.min(size - 2, cx + radius); x++) {
        const d = Math.hypot(x - cx, y - cy) / radius
        if (d < 1 && distance[y * size + x] < 1)
          now[y * size + x] -= strength * (0.5 + 0.5 * Math.cos(d * Math.PI))
      }
  }

  /** The rim is pushed all round at once, so a wave travels in to the middle. */
  pushRim(strength: number) {
    for (let i = 0; i < this.now.length; i++) {
      const across = (this.distance[i] - 0.84) / 0.15 // 0 to 1 over a soft-edged band
      if (across > 0 && across < 1) this.now[i] += strength * Math.sin(across * Math.PI)
    }
  }

  step() {
    const { size, now, before, distance } = this
    for (let y = 1; y < size - 1; y++)
      for (let i = y * size + 1; i < y * size + size - 1; i++) {
        if (distance[i] >= 1) continue
        before[i] =
          ((now[i - 1] + now[i + 1] + now[i - size] + now[i + size]) / 2 - before[i]) * DAMPING
      }
    this.now = before
    this.before = now
  }

  /** Which way the surface leans at a point, so things can float on it. */
  slope(atX: number, atY: number): [number, number] {
    const x = Math.min(this.size - 2, Math.max(1, Math.round(atX * this.size)))
    const i = Math.round(atY * this.size) * this.size + x
    const n = this.now
    return [n[i + 1] - n[i - 1], (n[i + this.size] ?? 0) - (n[i - this.size] ?? 0)]
  }

  /** Light from the top left: slopes facing it go pale, slopes facing away go amber. */
  paint(pixels: Uint8ClampedArray, [red, green, blue]: [number, number, number]) {
    const { size, now, distance } = this
    // Mid tones change most with light. Nearly full or empty channels hardly move,
    // which is what keeps dal yellow and rajma red instead of both going grey.
    const reach = (c: number) => 1.2 + 2.3 * (1 - Math.abs(c - 150) / 150)
    const [r, g, b] = [reach(red), reach(green), reach(blue)]
    for (let y = 0; y < size; y++)
      for (let x = 0; x < size; x++) {
        const i = y * size + x
        const p = i * 4
        // Corners are painted too: the page cuts the circle, with a smoother edge.
        const d = Math.min(1, distance[i])
        const lean = d < 1 ? (now[i + 1] - now[i - 1] + now[i + size] - now[i - size]) * 1.5 : 0
        const shine = lean > 9 ? (lean - 9) * 5 : 0
        // Deeper colour near the edge, and the bowl's own shadow along the top left.
        const deep = d * d * 30
        const shadow = Math.max(0, d - 0.62) * Math.max(0, 1 - (x + y) / size) * 190
        pixels[p] = red + lean * r + shine - deep * 0.8 - shadow * 0.8
        pixels[p + 1] = green + lean * g + shine - deep - shadow
        pixels[p + 2] = blue + lean * b + shine * 1.6 - deep * 0.7 - shadow * 0.5
        pixels[p + 3] = 255
      }
  }
}
