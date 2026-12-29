import { useCallback, useEffect, useMemo, useState } from 'react'
import { ROUTE_META_MAP, ROUTES } from '../config/navigation.js'
import { NavigationContext } from './contextObjects.js'

function readPathFromHash() {
  const hash = window.location.hash.replace(/^#/, '')
  if (hash && ROUTE_META_MAP[hash]) {
    return hash
  }
  return ROUTES.DASHBOARD
}

/**
 * Dependency-free navigation manager using URL hash routing.
 * Supports browser Back/Forward, direct links, and shared active case context.
 */
export function NavigationProvider({ children }) {
  const [activePath, setActivePath] = useState(() => readPathFromHash())
  const [selectedCaseId, setSelectedCaseId] = useState('INV-1389')
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false)
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false)

  useEffect(() => {
    const handleHashChange = () => {
      setActivePath(readPathFromHash())
    }
    window.addEventListener('hashchange', handleHashChange)
    return () => window.removeEventListener('hashchange', handleHashChange)
  }, [])

  const navigate = useCallback((nextPath, options = {}) => {
    const target = ROUTE_META_MAP[nextPath] ? nextPath : ROUTES.DASHBOARD
    if (options.caseId) {
      setSelectedCaseId(options.caseId)
    }
    if (window.location.hash !== `#${target}`) {
      window.location.hash = target
    }
    setActivePath(target)
    setIsMobileSidebarOpen(false)
  }, [])

  const goBack = useCallback(() => {
    window.history.back()
  }, [])

  const value = useMemo(
    () => ({
      activePath,
      selectedCaseId,
      setSelectedCaseId,
      isSidebarCollapsed,
      toggleSidebarCollapse: () => setIsSidebarCollapsed((prev) => !prev),
      isMobileSidebarOpen,
      setMobileSidebarOpen: setIsMobileSidebarOpen,
      toggleMobileSidebar: () => setIsMobileSidebarOpen((prev) => !prev),
      navigate,
      goBack,
    }),
    [activePath, selectedCaseId, isSidebarCollapsed, isMobileSidebarOpen, navigate, goBack],
  )

  return <NavigationContext.Provider value={value}>{children}</NavigationContext.Provider>
}
