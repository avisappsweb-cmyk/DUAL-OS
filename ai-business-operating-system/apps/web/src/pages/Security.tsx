import { motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api'
import { useAuth } from '../auth'
import { Badge, Button, ErrorMessage, GlassCard, PageHeader, Select } from '../components/ui'
import type { AuditLog, Agent, AIMode, Business } from '../types'

export default function Security() {
  const { business, setBusiness } = useAuth()
  const [mode, setMode] = useState<AIMode>(business?.ai_mode || 'approval')
  const [agents, setAgents] = useState<Agent[]>([])
  const [logs, setLogs] = useState<AuditLog[]>([])
  const [error, setError] = useState('')

  const load = async () => {
    try {
      const [agentItems, logItems] = await Promise.all([api<Agent[]>('/agents'), api<AuditLog[]>('/audit-logs')])
      setAgents(agentItems)
      setLogs(logItems)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load security controls')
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

  const toggleStop = async () => {
    const updated = await api<Business>(`/business/${business?.emergency_stopped ? 'resume' : 'emergency-stop'}`, { method: 'POST' })
    setBusiness(updated)
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="Security & Permissions" description="Owner-controlled autonomy, immediate AI pause, role-based access, and a complete audit trail." />
      <ErrorMessage message={error} />
      <div className="grid grid-2">
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Global AI permission</h2><Badge tone={business?.emergency_stopped ? 'danger' : 'success'}>{business?.emergency_stopped ? 'Stopped' : 'Active'}</Badge></div>
          <div className="stack"><Select value={mode} onChange={(event) => setMode(event.target.value as AIMode)}><option value="approval">Approval required</option><option value="draft">Draft only</option><option value="autonomous">Autonomous low-risk</option><option value="disabled">Disabled</option></Select><Button onClick={() => void saveMode()}>Save permission</Button><Button variant={business?.emergency_stopped ? 'secondary' : 'danger'} onClick={() => void toggleStop()}>{business?.emergency_stopped ? 'Resume AI operations' : 'Emergency stop all AI operations'}</Button></div>
        </GlassCard>
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Security posture</h2><Badge tone="success">Enforced</Badge></div>
          <div className="stack"><p className="muted">HttpOnly sessions with CSRF validation</p><p className="muted">Encrypted integration credentials</p><p className="muted">Tenant-isolated customer and memory records</p><p className="muted">Signed channel and telephony webhooks</p><p className="muted">Rate-limited authentication and public webhooks</p><p className="muted">Consent and do-not-call enforcement</p></div>
        </GlassCard>
      </div>
      <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Agent permissions</h2><Badge>{agents.length} agents</Badge></div>
        <div className="agent-list">{agents.map((agent) => <div className="agent-row" key={agent.key}><div><h3>{agent.name}</h3><p>{Object.entries(agent.permissions || {}).map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : String(value)}`).join(' · ')}</p></div><Badge tone={agent.enabled ? 'success' : 'neutral'}>{agent.enabled ? 'Enabled' : 'Disabled'}</Badge><Badge tone="warning">{agent.mode}</Badge><span /></div>)}</div>
      </GlassCard>
      <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Audit log</h2><Badge>{logs.length} events</Badge></div>
        <div className="table-wrap"><table><thead><tr><th>Time</th><th>Action</th><th>Entity</th><th>Details</th></tr></thead><tbody>{logs.map((log) => <tr key={log.id}><td>{new Date(log.created_at).toLocaleString()}</td><td>{log.action}</td><td>{log.entity_type}</td><td><code>{JSON.stringify(log.meta)}</code></td></tr>)}</tbody></table></div>
      </GlassCard>
    </motion.div>
  )
}
