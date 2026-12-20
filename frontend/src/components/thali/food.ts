/**
 * Draws the food on today's menu. A name is matched to a kind of food, and each kind
 * knows its colour and what floats in it. Unknown dishes get a plain curry, never a
 * wrong picture of something specific.
 */

type Rgb = [number, number, number]

type Bit =
  | 'leaf' | 'chilli' | 'jeera' | 'paneer' | 'bean' | 'chickpea' | 'cream' | 'potato' | 'pea' | 'nut' | 'halfEgg' // prettier-ignore

export interface Food {
  /** Dishes with a surface can fill the big bowl and ripple. */
  liquid: boolean
  rgb: Rgb
  bits: Bit[]
  /** How dry food sits on the plate. */
  shape?: 'grains' | 'flatbread' | 'cakes' | 'balls' | 'slices' | 'banana' | 'egg' | 'papad' | 'chunks'
}

const liquid = (rgb: Rgb, ...bits: Bit[]): Food => ({ liquid: true, rgb, bits })
const dry = (shape: Food['shape'], rgb: Rgb, ...bits: Bit[]): Food => ({ liquid: false, rgb, bits, shape })

// Order matters: "Jeera rice" is rice, "Aloo paratha" is bread, "Palak paneer" is green.
const FOODS: [RegExp, Food][] = [
  [/biryani|बिरयानी|pulao|पुलाव/i, dry('grains', [232, 172, 74], 'leaf', 'nut')],
  [/poha|पोहा|upma|उपमा|khichdi|खिचड़ी/i, dry('grains', [246, 208, 96], 'pea', 'leaf')],
  [/rice|chawal|चावल|राइस/i, dry('grains', [250, 248, 238], 'jeera')],
  [/paratha|पराठा|roti|रोटी|chapati|चपाती|naan|नान|puri|पूरी|bhatur|भटूर|dosa|डोसा|toast|bread/i, dry('flatbread', [232, 196, 138])],
  [/idli|इडली|vada|वड़ा|dhokla|ढोकला/i, dry('cakes', [250, 247, 238])],
  [/jamun|जामुन/i, dry('balls', [126, 54, 22], 'nut')],
  [/rasgulla|रसगुल्ला|laddu|लड्डू|ladoo/i, dry('balls', [250, 236, 200], 'nut')],
  [/salad|सलाद|cucumber|खीरा/i, dry('slices', [166, 206, 104])],
  [/banana|केला/i, dry('banana', [250, 212, 72])],
  [/papad|पापड़/i, dry('papad', [240, 206, 132])],
  [/boiled egg|उबला अंडा|उबले अंडे|omelette|ऑमलेट/i, dry('egg', [255, 253, 246])],
  [/palak|पालक|saag|साग/i, liquid([88, 128, 44], 'paneer', 'cream')],
  [/rajma|राजमा/i, liquid([158, 62, 34], 'bean', 'leaf')],
  [/chole|छोले|chana|चना|chickpea/i, liquid([178, 104, 42], 'chickpea', 'leaf')],
  [/paneer|पनीर|makhani|मखनी|makhni/i, liquid([232, 104, 34], 'paneer', 'cream')],
  [/egg|अंडा|अंडे/i, liquid([206, 92, 28], 'halfEgg', 'leaf')],
  [/chicken|चिकन|mutton|मटन|fish|मछली|kofta|कोफ्ता|korma|कोरमा/i, liquid([196, 84, 30], 'potato', 'leaf')],
  [/sambar|सांभर/i, liquid([214, 118, 36], 'pea', 'chilli')],
  [/dal|daal|दाल|kadhi|कढ़ी|rasam/i, liquid([247, 182, 44], 'leaf', 'chilli', 'jeera')],
  [/kheer|खीर|raita|रायता|curd|दही|dahi|milk|दूध|lassi|लस्सी/i, liquid([252, 246, 230], 'nut')],
  [/coconut|नारियल/i, liquid([240, 242, 222], 'leaf', 'chilli')],
  [/chutney|चटनी/i, liquid([112, 150, 52], 'jeera')],
  [/pickle|अचार|achar/i, liquid([190, 58, 22], 'chilli')],
  [/chai|चाय|tea|coffee|कॉफी|कॉफ़ी/i, liquid([186, 120, 70])],
  [/aloo|आलू|gobi|गोभी|bhindi|भिंडी|veg|सब्ज़ी|सब्जी|sabzi|matar|मटर|baingan|बैंगन/i, dry('chunks', [226, 160, 48], 'pea', 'leaf')],
] // prettier-ignore

const PLAIN_CURRY = liquid([218, 128, 42], 'leaf', 'jeera')
/** What the bowl holds when there is no menu to go by. */
export const PLAIN_DAL = liquid([247, 182, 44], 'leaf', 'chilli', 'jeera')

export const foodFor = (dish: string): Food =>
  FOODS.find(([names]) => names.test(dish.normalize('NFC')))?.[1] ?? PLAIN_CURRY

/** The dish that fills the big bowl: the first one with a surface. */
export const mainDish = (items: string[]): string | undefined =>
  items.find((item) => foodFor(item).liquid)

// --- Drawing ---------------------------------------------------------------

type Pen = CanvasRenderingContext2D

const css = ([r, g, b]: Rgb, shade = 1) =>
  `rgb(${[r, g, b].map((c) => Math.round(Math.min(255, c * shade))).join(' ')})`

/** The same "random" scatter every time, so a dish does not change between visits. */
function scatter(seed: number) {
  let state = seed * 9301 + 49297
  return () => (state = (state * 9301 + 49297) % 233280) / 233280
}

function disc(c: Pen, x: number, y: number, rx: number, ry = rx, turn = 0) {
  c.beginPath()
  c.ellipse(x, y, rx, ry, turn, 0, Math.PI * 2)
  c.fill()
}

function dropShadow(c: Pen, size: number) {
  c.shadowColor = 'rgb(60 28 0 / 0.4)'
  c.shadowOffsetX = c.shadowOffsetY = size * 0.45
  c.shadowBlur = size
}

/** One piece of garnish, drawn around the origin. `s` is roughly its radius. */
export function drawBit(c: Pen, bit: Bit, s: number) {
  dropShadow(c, s * 0.35)
  switch (bit) {
    case 'leaf':
      c.fillStyle = '#3f8a2c'
      disc(c, -0.55 * s, 0.1 * s, 0.5 * s)
      disc(c, 0.55 * s, 0.1 * s, 0.5 * s)
      disc(c, 0, -0.55 * s, 0.55 * s)
      c.shadowColor = 'transparent'
      c.strokeStyle = '#2a611b'
      c.lineWidth = 0.15 * s
      c.beginPath()
      c.moveTo(0, 1.1 * s)
      c.lineTo(0, -0.5 * s)
      c.stroke()
      break
    case 'chilli':
      c.strokeStyle = '#a8200f'
      c.lineWidth = 0.6 * s
      c.lineCap = 'round'
      c.beginPath()
      c.moveTo(-1.5 * s, 0.5 * s)
      c.quadraticCurveTo(0, -0.8 * s, 1.6 * s, 0.1 * s)
      c.stroke()
      break
    case 'jeera':
      c.fillStyle = '#6b3d0c'
      disc(c, 0, 0, 0.42 * s, 0.15 * s)
      break
    case 'paneer':
      c.fillStyle = '#fff6df'
      c.beginPath()
      c.roundRect(-s, -0.8 * s, 2 * s, 1.6 * s, 0.25 * s)
      c.fill()
      c.shadowColor = 'transparent'
      c.fillStyle = 'rgb(214 120 40 / 0.35)'
      disc(c, -0.4 * s, 0.2 * s, 0.35 * s, 0.2 * s)
      break
    case 'bean':
    case 'chickpea':
      c.fillStyle = bit === 'bean' ? '#7c2416' : '#e9bd72'
      disc(c, 0, 0, bit === 'bean' ? 0.95 * s : 0.75 * s, bit === 'bean' ? 0.55 * s : 0.7 * s)
      c.shadowColor = 'transparent'
      c.fillStyle = 'rgb(255 255 255 / 0.35)'
      disc(c, -0.25 * s, -0.2 * s, 0.25 * s, 0.12 * s, -0.5)
      break
    case 'potato':
      c.fillStyle = '#e8b860'
      c.beginPath()
      c.roundRect(-s, -0.75 * s, 2 * s, 1.5 * s, 0.6 * s)
      c.fill()
      break
    case 'pea':
      c.fillStyle = '#6fae3a'
      disc(c, 0, 0, 0.5 * s)
      break
    case 'nut':
      c.fillStyle = '#9db54c'
      disc(c, 0, 0, 0.7 * s, 0.25 * s)
      break
    case 'cream':
      c.shadowColor = 'transparent'
      c.strokeStyle = 'rgb(255 248 230 / 0.85)'
      c.lineWidth = 0.32 * s
      c.lineCap = 'round'
      c.beginPath()
      c.arc(0, 0, 2.1 * s, 0.4, 4.4)
      c.stroke()
      break
    case 'halfEgg':
      c.fillStyle = '#fffdf4'
      disc(c, 0, 0, 1.5 * s, 1.2 * s)
      c.shadowColor = 'transparent'
      c.fillStyle = '#f7a81b'
      disc(c, 0.1 * s, 0, 0.75 * s)
      break
  }
}

/** Where garnish sits, from 0 to 1 across the bowl. */
export interface Placed {
  bit: Bit
  x: number
  y: number
  turn: number
}

const COUNT: Record<Bit, number> = {
  leaf: 3, chilli: 1, jeera: 7, paneer: 5, bean: 9, chickpea: 8, cream: 1, potato: 4, pea: 7, nut: 6, halfEgg: 2,
} // prettier-ignore

/** Spread the garnish evenly, with the middle left open for the ripples. */
export function placeGarnish(food: Food): Placed[] {
  const random = scatter(food.rgb[0] + food.rgb[1])
  const all = food.bits.flatMap((bit) => Array.from({ length: COUNT[bit] }, () => bit))
  return all.map((bit, i) => {
    if (bit === 'cream') return { bit, x: 0.5, y: 0.5, turn: 0.6 }
    // The golden angle never lines up, so nothing clumps.
    const angle = i * 2.39996 + 0.7
    const distance = 0.16 + 0.21 * Math.sqrt((i + 0.5) / all.length)
    return {
      bit,
      x: 0.5 + Math.cos(angle) * distance,
      y: 0.5 + Math.sin(angle) * distance,
      turn: random() * Math.PI * 2,
    }
  })
}

/** A small, still picture of a dish, filling a square canvas. */
export function drawFood(c: Pen, food: Food, size: number) {
  const random = scatter(food.rgb[0] * 3 + food.rgb[2])
  const r = size / 2
  c.clearRect(0, 0, size, size)
  c.save()
  c.translate(r, r)

  const pile = (count: number, spread: number, draw: (x: number, y: number, i: number) => void) => {
    for (let i = 0; i < count; i++) {
      const angle = i * 2.39996
      const distance = spread * Math.sqrt((i + 0.4) / count)
      draw(Math.cos(angle) * distance, Math.sin(angle) * distance, i)
    }
  }

  if (food.liquid || food.shape === 'chunks') {
    const depth = c.createRadialGradient(-r * 0.25, -r * 0.3, 0, 0, 0, r)
    depth.addColorStop(0, css(food.rgb, 1.08))
    depth.addColorStop(0.7, css(food.rgb))
    depth.addColorStop(1, css(food.rgb, 0.68))
    c.fillStyle = depth
    disc(c, 0, 0, r)
    if (food.shape === 'chunks')
      pile(11, r * 0.68, (x, y, i) => {
        dropShadow(c, size * 0.02)
        c.fillStyle = css(i % 3 ? [244, 190, 84] : [250, 236, 206], 1)
        c.beginPath()
        c.roundRect(x - r * 0.17, y - r * 0.14, r * 0.34, r * 0.28, r * 0.1)
        c.fill()
      })
  }

  const colour = (shade: number) => css(food.rgb, shade)
  switch (food.shape) {
    case 'grains':
      dropShadow(c, size * 0.03)
      c.fillStyle = colour(0.86)
      disc(c, 0, 0, r * 0.86)
      c.shadowColor = 'transparent'
      pile(170, r * 0.8, (x, y) => {
        c.fillStyle = colour(0.9 + random() * 0.16)
        disc(c, x, y, r * 0.1, r * 0.034, random() * Math.PI)
      })
      break
    case 'flatbread':
      for (const [x, y, shade] of [[r * 0.06, r * 0.06, 0.86], [-r * 0.05, -r * 0.05, 1]] as const) {
        dropShadow(c, size * 0.02)
        c.fillStyle = colour(shade)
        disc(c, x, y, r * 0.84)
      }
      c.shadowColor = 'transparent'
      pile(13, r * 0.64, (x, y) => {
        c.fillStyle = `rgb(140 78 24 / ${0.25 + random() * 0.4})`
        disc(c, x - r * 0.05, y - r * 0.05, r * (0.05 + random() * 0.09), r * 0.06, random() * 3)
      })
      break
    case 'cakes':
      for (const [x, y] of [[-0.36, -0.28], [0.38, -0.18], [-0.02, 0.4]]) {
        dropShadow(c, size * 0.025)
        const puff = c.createRadialGradient(x * r - r * 0.1, y * r - r * 0.12, 0, x * r, y * r, r * 0.46)
        puff.addColorStop(0, '#fff')
        puff.addColorStop(1, colour(0.88))
        c.fillStyle = puff
        disc(c, x * r, y * r, r * 0.43)
      }
      break
    case 'balls':
      for (const [x, y] of [[-0.36, -0.2], [0.36, -0.24], [0.02, 0.36]]) {
        dropShadow(c, size * 0.03)
        const ball = c.createRadialGradient(x * r - r * 0.14, y * r - r * 0.16, r * 0.02, x * r, y * r, r * 0.4)
        ball.addColorStop(0, colour(1.9))
        ball.addColorStop(0.35, colour(1.15))
        ball.addColorStop(1, colour(0.7))
        c.fillStyle = ball
        disc(c, x * r, y * r, r * 0.38)
      }
      break
    case 'slices':
      pile(6, r * 0.5, (x, y, i) => {
        dropShadow(c, size * 0.015)
        c.fillStyle = i % 3 === 2 ? '#d8402c' : '#4e8a34'
        disc(c, x, y, r * 0.36)
        c.shadowColor = 'transparent'
        c.fillStyle = i % 3 === 2 ? '#f0796a' : '#dff0b6'
        disc(c, x, y, r * 0.3)
        c.fillStyle = 'rgb(255 255 255 / 0.6)'
        for (let k = 0; k < 6; k++) disc(c, x + Math.cos(k) * r * 0.14, y + Math.sin(k) * r * 0.14, r * 0.03)
      })
      break
    case 'banana':
      for (const shift of [0.16, -0.14]) {
        dropShadow(c, size * 0.025)
        c.strokeStyle = colour(shift > 0 ? 0.9 : 1)
        c.lineWidth = r * 0.34
        c.lineCap = 'round'
        c.beginPath()
        c.arc(shift * r, -r * 0.5, r * 0.86, 0.5, 2.5)
        c.stroke()
      }
      break
    case 'papad':
      dropShadow(c, size * 0.02)
      c.fillStyle = colour(1)
      disc(c, 0, 0, r * 0.88)
      c.shadowColor = 'transparent'
      pile(40, r * 0.78, (x, y) => {
        c.fillStyle = random() > 0.5 ? 'rgb(255 244 204 / 0.8)' : 'rgb(150 96 30 / 0.35)'
        disc(c, x, y, r * (0.03 + random() * 0.07))
      })
      break
    case 'egg':
      for (const [x, y, turn] of [[-0.3, -0.2, 0.5], [0.3, 0.24, -0.4]]) {
        c.save()
        c.translate(x * r, y * r)
        c.rotate(turn)
        drawBit(c, 'halfEgg', r * 0.33)
        c.restore()
      }
      break
  }

  for (const { bit, x, y, turn } of placeGarnish(food)) {
    if (food.shape === 'balls' && bit === 'nut' && random() > 0.6) continue
    c.save()
    c.translate((x - 0.5) * size, (y - 0.5) * size)
    c.rotate(turn)
    drawBit(c, bit, r * 0.15)
    c.restore()
  }
  c.restore()
}
