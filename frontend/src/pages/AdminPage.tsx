import { useCallback, useEffect, useMemo, useState } from 'react'
import { Complaints } from '../components/admin/Complaints'
import { Issues } from '../components/admin/Issues'
import { LoginForm } from '../components/admin/LoginForm'
import { MenuEditor } from '../components/admin/MenuEditor'
import { Suggestions } from '../components/admin/Suggestions'
import { useAdminToken } from '../hooks/useAdminToken'
import { adminApi, ApiError } from '../services/api'
import type { ComplaintAdmin, IssuesResponse, Overview, SuggestionAdmin } from '../types/api'

const REFRESH_MS = 15_000

export function AdminPage() {
  const [token, setToken] = useAdminToken()

  useEffect(() => {
    document.title = 'MessMate admin'
  }, [])

  if (!token) return <LoginForm title="MessMate admin" onLogin={setToken} />
  return <Dashboard token={token} onSignOut={() => setToken('')} />
}

interface Data {
  overview: Overview
  issues: IssuesResponse
  complaints: ComplaintAdmin[]
  suggestions: SuggestionAdmin[]
}

type Tab = 'issues' | 'complaints' | 'menu' | 'suggestions'

function Dashboard({ token, onSignOut }: { token: string; onSignOut: () => void }) {
  const api = useMemo(() => adminApi(token), [token])
  const [tab, setTab] = useState<Tab>('issues')
  const [data, setData] = useState<Data | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [loading, setLoading] = useState(false)

  const load = useCallback(
    () =>
      Promise.all([api.overview(), api.issues(), api.complaints(), api.suggestions()]).then(
        ([overview, issues, complaints, suggestions]) => {
          setData({ overview, issues, complaints, suggestions })
          setError(null)
        },
        (problem) =>
          setError(
            problem instanceof ApiError
              ? problem
              : new ApiError('server_error', 'Something went wrong.'),
          ),
      ),
    [api],
  )

  async function refresh() {
    setLoading(true)
    await load()
    setLoading(false)
  }

  useEffect(() => {
    void load()
    const timer = window.setInterval(() => !document.hidden && void load(), REFRESH_MS)
    return () => window.clearInterval(timer)
  }, [load])

  const tabs: [Tab, string][] = [
    ['issues', 'Issues'],
    ['complaints', 'Complaints'],
    ['menu', 'Menus'],
    ['suggestions', data ? `Suggestions (${data.overview.total_suggestions})` : 'Suggestions'],
  ]

  return (
    <div className="min-h-dvh">
      <header className="on-enamel bg-enamel text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-1 px-4 pt-3">
          <h1 className="text-2xl font-extrabold tracking-tight">MessMate admin</h1>
          <div className="flex gap-1">
            <a
              href="/kitchen"
              className="inline-flex min-h-11 items-center rounded-md px-3 pt-0.5 hover:bg-enamel-deep"
            >
              Kitchen mode
            </a>
            <button
              type="button"
              onClick={refresh}
              disabled={loading}
              className="min-h-11 rounded-md px-3 hover:bg-enamel-deep disabled:opacity-60"
            >
              {loading ? 'Refreshing…' : 'Refresh'}
            </button>
            <button
              type="button"
              onClick={onSignOut}
              className="min-h-11 rounded-md px-3 hover:bg-enamel-deep"
            >
              Sign out
            </button>
          </div>
          <nav aria-label="Sections" className="flex w-full flex-wrap gap-x-1">
            {tabs.map(([key, label]) => (
              <button
                key={key}
                type="button"
                aria-current={tab === key ? 'page' : undefined}
                onClick={() => setTab(key)}
                className="min-h-11 rounded-t-md px-3 hover:bg-enamel-deep aria-[current]:bg-enamel-deep aria-[current]:font-semibold"
              >
                {label}
              </button>
            ))}
          </nav>
        </div>
        <div className="painted-band" />
      </header>

      <main className="mx-auto max-w-6xl px-4 py-6">
        {error && (
          <div role="alert" className="mb-5 rounded-md bg-mirchi-pale px-4 py-2 text-mirchi">
            <p>{error.message}</p>
            <button
              type="button"
              onClick={error.code === 'admin_unauthorized' ? onSignOut : refresh}
              className="min-h-11 font-semibold underline underline-offset-4"
            >
              {error.code === 'admin_unauthorized' ? 'Enter the token again' : 'Try again'}
            </button>
          </div>
        )}
        {tab === 'menu' ? (
          <MenuEditor api={api} />
        ) : !data ? (
          !error && <p>Loading…</p>
        ) : tab === 'issues' ? (
          <Issues api={api} data={data.issues} onChanged={load} />
        ) : tab === 'complaints' ? (
          <Complaints
            api={api}
            overview={data.overview}
            complaints={data.complaints}
            onChanged={load}
          />
        ) : (
          <Suggestions api={api} suggestions={data.suggestions} onChanged={load} />
        )}
      </main>
    </div>
  )
}
