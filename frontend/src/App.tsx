import { AdminPage } from './pages/AdminPage'
import { KitchenPage } from './pages/KitchenPage'
import { StudentPage } from './pages/StudentPage'

// Three separate pages for three kinds of people, so a router would add nothing.
export function App() {
  switch (window.location.pathname.replace(/\/+$/, '')) {
    case '/admin':
      return <AdminPage />
    case '/kitchen':
      return <KitchenPage />
    default:
      return <StudentPage />
  }
}
