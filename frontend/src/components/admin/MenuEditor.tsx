import { useEffect, useState, type FormEvent } from 'react'
import { api as publicApi, ApiError, type AdminApi } from '../../services/api'
import { copyFor } from '../../services/copy'
import type { MealType, MenuResponse } from '../../types/api'
import { CloseIcon } from '../shared/icons'
import { MenuCard } from '../shared/MenuCard'
import { hostelToday } from './format'

const copy = copyFor('en-IN')
const MEALS: MealType[] = ['breakfast', 'lunch', 'dinner']
const itemsFor = (menu: MenuResponse, meal: MealType) =>
  menu.meals.find((m) => m.meal_type === meal)?.items ?? []

export function MenuEditor({ api }: { api: AdminApi }) {
  const [date, setDate] = useState(hostelToday)
  const [meal, setMeal] = useState<MealType>('breakfast')
  const [saved, setSaved] = useState<MenuResponse | null>(null)
  const [items, setItems] = useState<string[]>([])
  const [newItem, setNewItem] = useState('')
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null)

  function fail(problem: unknown) {
    setMessage({
      ok: false,
      text: problem instanceof ApiError ? problem.message : 'Something went wrong.',
    })
  }

  // Reads the same public endpoint students use, so the preview cannot disagree.
  useEffect(() => {
    let current = true // ignore a slow answer for a date that is no longer selected
    publicApi.menuFor(date).then((menu) => {
      if (!current) return
      setSaved(menu)
      setItems(itemsFor(menu, meal))
    }, fail)
    return () => {
      current = false
    }
  }, [date, meal])

  const unsaved = saved !== null && JSON.stringify(items) !== JSON.stringify(itemsFor(saved, meal))

  function change(next: () => void) {
    if (unsaved && !window.confirm('Leave without saving this menu?')) return
    setMessage(null)
    next()
  }

  function addItem(event: FormEvent) {
    event.preventDefault()
    const item = newItem.trim()
    if (item && !items.some((i) => i.toLowerCase() === item.toLowerCase())) {
      setItems([...items, item])
      setMessage(null)
    }
    setNewItem('')
  }

  async function save() {
    setSaving(true)
    setMessage(null)
    try {
      await api.saveMenu({ menu_date: date, meal_type: meal, items })
      const menu = await publicApi.menuFor(date)
      setSaved(menu)
      setItems(itemsFor(menu, meal))
      setMessage({ ok: true, text: `${copy.meals[meal]} saved. Students see it now.` })
    } catch (problem) {
      fail(problem)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="grid items-start gap-8 lg:grid-cols-2">
      <section aria-label="Edit menu">
        <div className="flex flex-wrap items-end gap-4">
          <div>
            <label htmlFor="menu-date" className="mb-1 block">
              Date
            </label>
            <input
              id="menu-date"
              type="date"
              value={date}
              onChange={(event) => {
                const next = event.target.value
                if (next) change(() => setDate(next))
              }}
              className="min-h-12 rounded-md border border-ink-soft bg-white px-3"
            />
          </div>
          <div
            role="group"
            aria-label="Meal"
            className="flex overflow-hidden rounded-md border border-enamel"
          >
            {MEALS.map((option) => (
              <button
                key={option}
                type="button"
                aria-pressed={meal === option}
                onClick={() => option !== meal && change(() => setMeal(option))}
                className="min-h-12 bg-white px-4 focus-visible:-outline-offset-4 aria-pressed:bg-enamel aria-pressed:text-white"
              >
                {copy.meals[option]}
              </button>
            ))}
          </div>
        </div>

        {items.length > 0 ? (
          <ul className="mt-5 divide-y divide-wall-line rounded-lg border border-wall-line bg-white">
            {items.map((item) => (
              <li key={item} className="flex items-center justify-between gap-3 py-1 pr-1 pl-4">
                <span className="min-w-0 break-words">{item}</span>
                <button
                  type="button"
                  aria-label={`Remove ${item}`}
                  onClick={() => {
                    setItems(items.filter((i) => i !== item))
                    setMessage(null)
                  }}
                  className="grid size-11 shrink-0 place-items-center rounded-md pt-0 hover:bg-wall"
                >
                  <CloseIcon className="size-5" />
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-5">No items yet. Add the first one below.</p>
        )}

        <form onSubmit={addItem} className="mt-4">
          <label htmlFor="new-item" className="mb-1 block">
            Food item
          </label>
          <div className="flex gap-3">
            <input
              id="new-item"
              value={newItem}
              onChange={(event) => setNewItem(event.target.value)}
              maxLength={80}
              autoComplete="off"
              className="min-h-12 min-w-0 flex-1 rounded-md border border-ink-soft bg-white px-3"
            />
            <button
              type="submit"
              disabled={!newItem.trim() || items.length >= 30}
              className="min-h-12 rounded-md border border-enamel px-5 font-semibold text-enamel hover:bg-white disabled:opacity-60"
            >
              Add item
            </button>
          </div>
        </form>

        <button
          type="button"
          onClick={save}
          disabled={!unsaved || saving}
          className="mt-4 min-h-12 rounded-md bg-enamel px-6 font-semibold text-white hover:bg-enamel-deep disabled:opacity-60"
        >
          {saving ? 'Saving…' : `Save ${copy.meals[meal].toLowerCase()}`}
        </button>
        {message && (
          <p
            role={message.ok ? 'status' : 'alert'}
            className={`mt-3 rounded-md px-3 py-2 ${message.ok ? 'bg-white text-enamel' : 'bg-mirchi-pale text-mirchi'}`}
          >
            {message.text}
          </p>
        )}
      </section>

      <section>
        <h2 className="mb-3 text-lg font-semibold">What students see now</h2>
        {saved ? <MenuCard menu={saved} copy={copy} language="en-IN" /> : <p>Loading…</p>}
      </section>
    </div>
  )
}
