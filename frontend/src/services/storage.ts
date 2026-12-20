// Browser storage can be blocked (private mode, strict settings). The app must still
// work without it, so every read and write is allowed to fail.

function read<T>(store: () => Storage, key: string, fallback: T): T {
  try {
    const raw = store().getItem(key)
    return raw === null ? fallback : (JSON.parse(raw) as T)
  } catch {
    return fallback
  }
}

function write(store: () => Storage, key: string, value: unknown): void {
  try {
    store().setItem(key, JSON.stringify(value))
  } catch {
    // Nothing to do: the page keeps working from memory.
  }
}

const local = () => window.localStorage // kept after the browser closes
const tab = () => window.sessionStorage // gone when the tab closes

export const loadLocal = <T>(key: string, fallback: T) => read(local, key, fallback)
export const saveLocal = (key: string, value: unknown) => write(local, key, value)
export const loadTab = <T>(key: string, fallback: T) => read(tab, key, fallback)
export const saveTab = (key: string, value: unknown) => write(tab, key, value)

const TICKETS = 'messmate.tickets'

export const savedTickets = () => loadLocal<string[]>(TICKETS, [])
export const rememberTicket = (code: string) =>
  saveLocal(TICKETS, [code, ...savedTickets().filter((c) => c !== code)].slice(0, 10))
