import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './auth'
import Layout from './components/Layout'
import AuthPage from './pages/AuthPage'
import Dashboard from './pages/Dashboard'
import CommandCentre from './pages/CommandCentre'
import Inbox from './pages/Inbox'
import Voice from './pages/Voice'
import Crm from './pages/Crm'
import Automations from './pages/Automations'
import Agents from './pages/Agents'
import Knowledge from './pages/Knowledge'
import Analytics from './pages/Analytics'
import Notifications from './pages/Notifications'
import Integrations from './pages/Integrations'
import Security from './pages/Security'
import SettingsPage from './pages/SettingsPage'
import Account from './pages/Account'

function Protected() {
  const { user, loading } = useAuth()
  if (loading) return <div className="app-loading"><div className="brand-mark large">AI</div><span>Opening your workspace…</span></div>
  if (!user) return <AuthPage />
  return <Layout />
}

export default function App() {
  return (
    <Routes>
      <Route element={<Protected />}>
        <Route index element={<Dashboard />} />
        <Route path="command" element={<CommandCentre />} />
        <Route path="inbox" element={<Inbox />} />
        <Route path="whatsapp" element={<Inbox channel="whatsapp" />} />
        <Route path="instagram" element={<Inbox channel="instagram" />} />
        <Route path="facebook" element={<Inbox channel="facebook" />} />
        <Route path="email" element={<Inbox channel="email" email />} />
        <Route path="voice" element={<Voice />} />
        <Route path="crm" element={<Crm />} />
        <Route path="pipeline" element={<Crm pipeline />} />
        <Route path="leads" element={<Crm leads />} />
        <Route path="automations" element={<Automations />} />
        <Route path="agents" element={<Agents />} />
        <Route path="knowledge" element={<Knowledge />} />
        <Route path="analytics" element={<Analytics />} />
        <Route path="notifications" element={<Notifications />} />
        <Route path="integrations" element={<Integrations />} />
        <Route path="security" element={<Security />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="account" element={<Account />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  )
}
