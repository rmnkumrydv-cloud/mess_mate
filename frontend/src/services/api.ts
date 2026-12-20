import type {
  Briefing,
  ChatRequest,
  ChatResponse,
  ComplaintAdmin,
  ComplaintPublic,
  ComplaintStatus,
  Health,
  HeardIntent,
  IssuesResponse,
  Language,
  MealMenu,
  MealType,
  MenuResponse,
  Overview,
  SuggestionAdmin,
} from '../types/api'

/** Every failure in the app is one of these. `code` picks the words to show. */
export class ApiError extends Error {
  code: string

  constructor(code: string, message: string) {
    super(message)
    this.code = code
  }
}

interface Options {
  method?: string
  body?: unknown
  adminToken?: string
  timeoutMs?: number
}

async function request<T>(path: string, options: Options = {}): Promise<T> {
  const headers: Record<string, string> = {}
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  if (options.adminToken) headers.Authorization = `Bearer ${options.adminToken}`

  let response: Response
  try {
    response = await fetch(path, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: AbortSignal.timeout(options.timeoutMs ?? 10_000),
    })
  } catch (error) {
    const timedOut = error instanceof DOMException && error.name === 'TimeoutError'
    throw new ApiError(timedOut ? 'timeout' : 'network', 'Could not reach the MessMate server.')
  }

  const body = await response.json().catch(() => null)
  if (response.ok && body !== null) return body as T
  // No JSON error means a proxy answered for a server that is not running.
  throw new ApiError(
    body?.error?.code ?? 'network',
    body?.error?.message ?? 'Could not reach the MessMate server.',
  )
}

export const api = {
  health: () => request<Health>('/api/health'),
  menuToday: () => request<MenuResponse>('/api/menu/today'),
  menuFor: (date: string) => request<MenuResponse>(`/api/menu?date=${encodeURIComponent(date)}`),
  complaint: (code: string) =>
    request<ComplaintPublic>(`/api/complaints/${encodeURIComponent(code)}`),
  // Up to three model calls of 15 seconds each can happen on the server.
  chat: (body: ChatRequest) =>
    request<ChatResponse>('/api/chat', { method: 'POST', body, timeoutMs: 50_000 }),
}

export function adminApi(adminToken: string) {
  const call = <T>(path: string, method = 'GET', body?: unknown) =>
    request<T>(`/api/admin${path}`, { method, body, adminToken })
  return {
    overview: () => call<Overview>('/overview'),
    complaints: () => call<ComplaintAdmin[]>('/complaints'),
    updateComplaint: (id: number, body: { status: ComplaintStatus; admin_note: string }) =>
      call<ComplaintAdmin>(`/complaints/${id}`, 'PATCH', body),
    issues: () => call<IssuesResponse>('/issues'),
    replyToIssue: (body: {
      complaint_ids: number[]
      note?: string
      status: 'in_progress' | 'resolved'
    }) => call<{ updated: number; people: number }>('/issues/reply', 'POST', body),
    briefing: (language: Language) => call<Briefing>(`/briefing?language=${language}`),
    praiseHeard: (ids: number[]) =>
      call<{ updated: number }>('/praise/heard', 'POST', { ids }),
    heard: (text: string) =>
      call<{ intent: HeardIntent }>('/kitchen/heard', 'POST', { text }),
    saveMenu: (body: { menu_date: string; meal_type: MealType; items: string[] }) =>
      call<MealMenu>('/menu', 'PUT', body),
    suggestions: () => call<SuggestionAdmin[]>('/suggestions'),
    markReviewed: (id: number) =>
      call<SuggestionAdmin>(`/suggestions/${id}`, 'PATCH', { status: 'reviewed' }),
  }
}

export type AdminApi = ReturnType<typeof adminApi>
