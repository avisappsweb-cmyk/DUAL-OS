import { AnimatePresence, motion } from 'framer-motion'
import { BarChart3, Bot, Boxes, ChevronDown, Inbox, LayoutDashboard, LogOut, Menu, MessageCircle, Phone, Settings, ShieldAlert, Sun, Moon, Workflow, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router-dom'
import { api } from '../api'
import { useAuth } from '../auth'
import type { Business } from '../types'
import { Badge, Button } from './ui'

const groups = [
  {
    label: 'Workspace',
    items: [
      { to: '/', label: 'Overview', icon: LayoutDashboard },
      { to: '/command', label: 'AI Command Centre', icon: Bot },
      { to: '/inbox', label: 'Unified Inbox', icon: Inbox },
      { to: '/voice', label: 'Voice Calling', icon: Phone },
      { to: '/crm', label: 'Customer CRM', icon: Boxes }
    ]
  },
  {
    label: 'Channels',
    items: [
      { to: '/whatsapp', label: 'WhatsApp', icon: MessageCircle },
      { to: '/instagram', label: 'Instagram', icon: MessageCircle },
      { to: '/facebook', label: 'Facebook', icon: MessageCircle },
      { to: '/email', label: 'Email', icon: Inbox }
    ]
  },
  {
    label: 'Growth & Automation',
    items: [
      { to: '/pipeline', label: 'Sales Pipeline', icon: BarChart3 },
      { to: '/leads', label: 'Lead Management', icon: Boxes },
      { to: '/automations', label: 'Automation Builder', icon: Workflow },
      { to: '/agents', label: 'AI Agents', icon: Bot },
      { to: '/knowledge', label: 'Knowledge Base', icon: Boxes }
    ]
  },
  {
    label: 'Control',
    items: [
      { to: '/analytics', label: 'Analytics', icon: BarChart3 },
      { to: '/notifications', label: 'Notifications', icon: Inbox },
      { to: '/integrations', label: 'Integrations', icon: Boxes },
      { to: '/security', label: 'Security', icon: ShieldAlert },
      { to: '/settings', label: 'Business Settings', icon: Settings },
      { to: '/account', label: 'Account', icon: Settings }
    ]
  }
]

const mobileItems = [
  { to: '/', label: 'Home', icon: LayoutDashboard },
  { to: '/inbox', label: 'Inbox', icon: Inbox },
  { to: '/crm', label: 'CRM', icon: Boxes },
  { to: '/automations', label: 'Flows', icon: Workflow },
  { to: '/settings', label: 'Settings', icon: Settings }
]

export default function Layout() {
  const { business, businesses, selectBusiness, logout, setBusiness } = useAuth()
  const [drawer, setDrawer] = useState(false)
  const [dark, setDark] = useState(() => localStorage.getItem('aibios_theme') !== 'light')
  const navigate = useNavigate()

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark)
    localStorage.setItem('aibios_theme', dark ? 'dark' : 'light')
  }, [dark])

  if (!business) return null

  const toggleEmergency = async () => {
    const updated = await api<Business>(`/business/${business.emergency_stopped ? 'resume' : 'emergency-stop'}`, { method: 'POST' })
    setBusiness(updated)
  }

  const nav = (items: typeof groups[number]['items'], onNavigate?: () => void) => (
    <div className="nav-group">
      {items.map((item) => (
        <NavLink key={item.to} to={item.to} end={item.to === '/'} onClick={onNavigate} className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}>
          <item.icon size={18} />
          <span>{item.label}</span>
        </NavLink>
      ))}
    </div>
  )

  return (
    <div className="app-shell">
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />
      <aside className="sidebar glass-card">
        <div className="brand">
          <div className="brand-mark">AI</div>
          <div><strong>Business OS</strong><span>Autonomous workspace</span></div>
        </div>
        <div className="business-switch">
          <select value={business.id} onChange={(event) => void selectBusiness(event.target.value)}>
            {businesses.map((item) => <option key={item.business_id} value={item.business_id}>{item.name}</option>)}
          </select>
          <ChevronDown size={15} />
        </div>
        <nav className="sidebar-nav">
          {groups.map((group) => (
            <div key={group.label} className="nav-section">
              <span className="nav-label">{group.label}</span>
              {nav(group.items)}
            </div>
          ))}
        </nav>
        <button className="logout-button" onClick={() => void logout().then(() => navigate('/'))}><LogOut size={17} /> Sign out</button>
      </aside>

      <AnimatePresence>
        {drawer && (
          <motion.div className="drawer-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={() => setDrawer(false)}>
            <motion.aside className="sidebar mobile-drawer glass-card" initial={{ x: -320 }} animate={{ x: 0 }} exit={{ x: -320 }} onClick={(event) => event.stopPropagation()}>
              <div className="brand">
                <div className="brand-mark">AI</div>
                <div><strong>Business OS</strong><span>{business.name}</span></div>
                <button className="icon-button drawer-close" onClick={() => setDrawer(false)}><X size={18} /></button>
              </div>
              <nav className="sidebar-nav">
                {groups.map((group) => <div key={group.label} className="nav-section"><span className="nav-label">{group.label}</span>{nav(group.items, () => setDrawer(false))}</div>)}
              </nav>
            </motion.aside>
          </motion.div>
        )}
      </AnimatePresence>

      <main className="main-shell">
        <header className="topbar glass-card">
          <button className="icon-button mobile-menu" onClick={() => setDrawer(true)} aria-label="Open navigation"><Menu size={20} /></button>
          <div className="topbar-title">
            <strong>{business.name}</strong>
            <Badge tone={business.emergency_stopped ? 'danger' : business.ai_mode === 'autonomous' ? 'success' : 'info'}>{business.emergency_stopped ? 'Paused' : business.ai_mode}</Badge>
          </div>
          <div className="topbar-actions">
            <button className="icon-button" onClick={() => setDark(!dark)} aria-label="Toggle theme">{dark ? <Sun size={18} /> : <Moon size={18} />}</button>
            <Button variant={business.emergency_stopped ? 'secondary' : 'danger'} onClick={() => void toggleEmergency()}><ShieldAlert size={16} />{business.emergency_stopped ? 'Resume AI' : 'Emergency stop'}</Button>
          </div>
        </header>
        <div className="page-content">
          <Outlet />
        </div>
        <nav className="mobile-bottom-nav glass-card">
          {mobileItems.map((item) => (
            <NavLink key={item.to} to={item.to} end={item.to === '/'} className={({ isActive }) => isActive ? 'active' : ''}>
              <item.icon size={19} /><span>{item.label}</span>
            </NavLink>
          ))}
        </nav>
      </main>
    </div>
  )
}
