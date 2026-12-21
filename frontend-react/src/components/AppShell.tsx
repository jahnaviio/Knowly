import { useState } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  BarChart3,
  ChevronLeft,
  CircleHelp,
  Files,
  Home,
  Menu,
  MessageSquareText,
  Moon,
  Settings,
  Sun,
  X,
} from 'lucide-react'
import { Logo } from './Logo'

const primaryNav = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/ask', label: 'Ask Knowly', icon: MessageSquareText },
  { to: '/documents', label: 'Document Library', icon: Files },
]

const adminNav = [
  { to: '/evaluation', label: 'Evaluation Lab', icon: CircleHelp },
  { to: '/insights', label: 'Performance Insights', icon: BarChart3 },
  { to: '/settings', label: 'Settings', icon: Settings },
]

export function AppShell() {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [theme, setTheme] = useState<'light' | 'dark'>(() => (localStorage.getItem('knowly-theme') as 'dark' | null) ?? 'light')
  const location = useLocation()

  const toggleTheme = () => {
    const next = theme === 'light' ? 'dark' : 'light'
    setTheme(next)
    localStorage.setItem('knowly-theme', next)
    document.documentElement.dataset.theme = next
  }

  const closeMobile = () => setMobileOpen(false)

  const renderNav = (items: typeof primaryNav) => items.map((item) => {
    const Icon = item.icon
    return (
      <NavLink key={item.to} to={item.to} onClick={closeMobile} className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
        <Icon size={18} strokeWidth={1.8} />
        {!collapsed && <span>{item.label}</span>}
      </NavLink>
    )
  })

  return (
    <div className="app-shell">
      <aside className={`sidebar ${collapsed ? 'collapsed' : ''} ${mobileOpen ? 'mobile-open' : ''}`}>
        <div className="sidebar-head">
          <Logo compact={collapsed} />
          <button className="icon-button sidebar-close" onClick={closeMobile} aria-label="Close navigation"><X size={18} /></button>
          <button className="icon-button collapse-button" onClick={() => setCollapsed((value) => !value)} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
            <ChevronLeft size={18} className={collapsed ? 'rotate-180' : ''} />
          </button>
        </div>

        <nav className="sidebar-nav" aria-label="Primary navigation">
          <div className="nav-group">
            {!collapsed && <div className="nav-label">Workspace</div>}
            {renderNav(primaryNav)}
          </div>
          <div className="nav-group admin-group">
            {!collapsed && <div className="nav-label">Administration</div>}
            {renderNav(adminNav)}
          </div>
        </nav>

        <button className="theme-button" onClick={toggleTheme} title="Change theme">
          {theme === 'light' ? <Moon size={17} /> : <Sun size={17} />}
          {!collapsed && <span>{theme === 'light' ? 'Dark theme' : 'Light theme'}</span>}
        </button>
      </aside>

      {mobileOpen && <button className="sidebar-backdrop" aria-label="Close navigation" onClick={closeMobile} />}

      <main className="main-content">
        <header className="mobile-header">
          <button className="icon-button" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu size={20} /></button>
          <Logo />
          <div />
        </header>
        <div className="page-wrap" key={location.pathname}>
          <Outlet />
        </div>
      </main>
    </div>
  )
}
