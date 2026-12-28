import { motion } from 'framer-motion'
import { ArrowRight, RefreshCw } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, jsonBody } from '../api'
import { useAuth } from '../auth'
import { Badge, Button, ErrorMessage, GlassCard, PageHeader, Select, StatCard } from '../components/ui'
import type { AIMode, AnalyticsOverview, AppNotification, Business, Conversation } from '../types'

export default function Dashboard() {
  const { business, setBusiness } = useAuth()
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null)
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [notifications, setNotifications] = useState<AppNotification[]>([])
  const [mode, setMode] = useState<AIMode>(business?.ai_mode || 'approval')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setError('')
    try {
      const [stats, inbox, items] = await Promise.all([
        api<AnalyticsOverview>('/analytics/overview'),
        api<Conversation[]>('/conversations'),
        api<AppNotification[]>('/notifications')
      ])
      setAnalytics(stats)
      setConversations(inbox.slice(0, 6))
      setNotifications(items.filter((item) => !item.read).slice(0, 4))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load dashboard')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load()
  }, [])

  useEffect(() => {
    if (business) setMode(business.ai_mode)
  }, [business])

  const saveMode = async () => {
    const updated = await api<Business>('/business', { method: 'PATCH', body: jsonBody({ ai_mode: mode }) })
    setBusiness(updated)
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader
        title={`Good to see you, ${business?.name || 'there'}`}
        description="A live view of your customers, conversations, and controlled AI operation."
        actions={<Button variant="secondary" onClick={() => void load()}><RefreshCw size={16} /> Refresh</Button>}
      />
      <ErrorMessage message={error} />
      <div className="grid grid-4">
        <StatCard label="Customers" value={analytics?.customers ?? '—'} detail="Tenant-scoped CRM records" />
        <StatCard label="Conversations" value={analytics?.conversations ?? '—'} detail="Across all connected channels" />
        <StatCard label="Calls" value={analytics?.calls ?? '—'} detail="Consent-checked voice activity" />
        <StatCard label="Quoted value" value={analytics ? `${(analytics.quotes_value / 100).toLocaleString()} ${analytics.currency}` : '—'} detail="Exact product-record quotations" />
      </div>
      <div className="grid grid-2" style={{ marginTop: 16 }}>
        <GlassCard className="card-padded">
          <div className="card-title"><h2>AI operating mode</h2><Badge tone={business?.emergency_stopped ? 'danger' : 'info'}>{business?.emergency_stopped ? 'Paused' : mode}</Badge></div>
          <p className="muted">Autonomous mode only sends low-risk messages through connected channels. Approval mode keeps every AI reply as a draft.</p>
          <div className="stack" style={{ marginTop: 16 }}>
            <Select value={mode} onChange={(event) => setMode(event.target.value as AIMode)}>
              <option value="approval">Approval required</option>
              <option value="draft">Draft only</option>
              <option value="autonomous">Autonomous low-risk</option>
              <option value="disabled">Disabled</option>
            </Select>
            <Button onClick={() => void saveMode()}>Save operating mode</Button>
          </div>
        </GlassCard>
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Unread notifications</h2><Link to="/notifications" className="muted">View all</Link></div>
          <div className="stack">
            {notifications.length === 0 && <p className="muted">You’re all caught up.</p>}
            {notifications.map((item) => <div key={item.id}><strong>{item.title}</strong><p className="muted">{item.body}</p></div>)}
          </div>
        </GlassCard>
      </div>
      <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Recent conversations</h2><Link to="/inbox" className="muted">Open inbox</Link></div>
        <div className="stack">
          {loading && <p className="muted">Loading live workspace…</p>}
          {!loading && conversations.length === 0 && <p className="muted">No conversations yet. Connect a channel or use the native website inbox.</p>}
          {conversations.map((item) => (
            <Link key={item.id} to={item.channel === 'email' ? '/email' : `/${item.channel}`} className="conversation-item">
              <strong>{item.customer_name}</strong>
              <span>{item.last_message || item.subject}</span>
              <ArrowRight size={15} />
            </Link>
          ))}
        </div>
      </GlassCard>
    </motion.div>
  )
}
