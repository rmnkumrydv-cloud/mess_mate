import { AdminPage } from './pages/AdminPage'
import { StudentPage } from './pages/StudentPage'

// Two pages with no links between them, so a router library would add nothing.
export function App() {
  const isAdmin = window.location.pathname.replace(/\/+$/, '') === '/admin'
  return isAdmin ? <AdminPage /> : <StudentPage />
}
