import { motion } from 'framer-motion'
import { RefreshCw } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Area, AreaChart, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../api'
import { Button, ErrorMessage, GlassCard, PageHeader, StatCard } from '../components/ui'
import type { AnalyticsOverview } from '../types'

const colors = ['#8b7cff', '#4cc9f0', '#ff7ac8', '#42d3a4', '#f2bd62']

export default function Analytics() {
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null)
  const [error, setError] = useState('')

  const load = async () => {
    setError('')
    try {
      setAnalytics(await api<AnalyticsOverview>('/analytics/overview'))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load analytics')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="Business Analytics" description="Live operational signals from customers, conversations, calls, quotations, and workflows." actions={<Button variant="secondary" onClick={() => void load()}><RefreshCw size={16} /> Refresh</Button>} />
      <ErrorMessage message={error} />
      <div className="grid grid-4">
        <StatCard label="Customers" value={analytics?.customers ?? '—'} />
        <StatCard label="Conversations" value={analytics?.conversations ?? '—'} />
        <StatCard label="Calls" value={analytics?.calls ?? '—'} />
        <StatCard label="Quoted value" value={analytics ? `${(analytics.quotes_value / 100).toLocaleString()} ${analytics.currency}` : '—'} />
      </div>
      <div className="grid grid-2" style={{ marginTop: 16 }}>
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Activity — last 7 days</h2></div>
          <div style={{ width: '100%', height: 300 }}><ResponsiveContainer><AreaChart data={analytics?.daily_events || []}><defs><linearGradient id="activity" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#8b7cff" stopOpacity={0.55} /><stop offset="100%" stopColor="#8b7cff" stopOpacity={0.02} /></linearGradient></defs><XAxis dataKey="date" stroke="var(--muted)" fontSize={11} /><YAxis allowDecimals={false} stroke="var(--muted)" fontSize={11} /><Tooltip contentStyle={{ background: 'var(--glass-strong)', border: '1px solid var(--glass-border)', borderRadius: 14, color: 'var(--text)' }} /><Area type="monotone" dataKey="events" stroke="#8b7cff" fill="url(#activity)" /></AreaChart></ResponsiveContainer></div>
        </GlassCard>
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Conversation channels</h2></div>
          <div style={{ width: '100%', height: 300 }}><ResponsiveContainer><PieChart><Pie data={analytics?.channels || []} dataKey="count" nameKey="channel" innerRadius={70} outerRadius={110} paddingAngle={5}>{(analytics?.channels || []).map((item, index) => <Cell key={item.channel} fill={colors[index % colors.length]} />)}</Pie><Tooltip contentStyle={{ background: 'var(--glass-strong)', border: '1px solid var(--glass-border)', borderRadius: 14 }} /><Legend /></PieChart></ResponsiveContainer></div>
        </GlassCard>
      </div>
    </motion.div>
  )
}
