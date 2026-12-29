import { Header } from '../components/Header/Header.jsx'
import { Sidebar } from '../components/Sidebar/Sidebar.jsx'
import { useNavigation } from '../hooks/useNavigation.js'
import './MainLayout.css'

export function MainLayout({ cases = [], headerActions, children }) {
  const { isSidebarCollapsed } = useNavigation()

  return (
    <div className={`fq-shell ${isSidebarCollapsed ? 'sidebar-collapsed' : ''}`}>
      <Sidebar />
      <div className="fq-shell-main">
        <Header cases={cases} headerActions={headerActions} />
        <main className="fq-content">{children}</main>
      </div>
    </div>
  )
}
