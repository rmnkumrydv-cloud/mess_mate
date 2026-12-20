import { useCallback, useState } from 'react'
import { loadTab, saveTab } from '../services/storage'

const KEY = 'messmate.admin'

/** Shared by the admin and kitchen pages. Kept for the tab, so closing it signs out. */
export function useAdminToken(): [string, (token: string) => void] {
  const [token, setToken] = useState(() => loadTab(KEY, ''))
  const change = useCallback((next: string) => {
    saveTab(KEY, next)
    setToken(next)
  }, [])
  return [token, change]
}
