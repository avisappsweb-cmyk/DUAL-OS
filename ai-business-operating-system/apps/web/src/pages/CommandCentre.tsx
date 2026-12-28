import { motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api'
import { useAuth } from '../auth'
import { Badge, Button, ErrorMessage, Field, GlassCard, PageHeader, Select, Textarea } from '../components/ui'
import type { Agent, AIMode, Business } from '../types'

interface AgentResult {
  draft: string
  provider_used: boolean
  requires_approval: boolean
  sources: { filename: string; excerpt: string }[]
}

export default function CommandCentre() {
  const { business, setBusiness } = useAuth()
  const [agents, setAgents] = useState<Agent[]>([])
  const [mode, setMode] = useState<AIMode>(business?.ai_mode || 'approval')
  const [agentKey, setAgentKey] = useState('customer_support')
  const [input, setInput] = useState('What products do you offer and what are the confirmed prices?')
  const [result, setResult] = useState<AgentResult | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    void api<Agent[]>('/agents').then(setAgents).catch((reason) => setError(reason.message))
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

  const execute = async () => {
    setError('')
    setResult(null)
    setLoading(true)
    try {
      setResult(await api<AgentResult>(`/agents/${agentKey}/execute`, { method: 'POST', body: jsonBody({ input, agent_key: agentKey }) }))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Agent execution failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="AI Command Centre" description="Control autonomy, inspect agent status, and test grounded replies before they reach customers." />
      <ErrorMessage message={error} />
      <div className="grid grid-2">
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Global control</h2><Badge tone={business?.emergency_stopped ? 'danger' : 'success'}>{business?.emergency_stopped ? 'Stopped' : 'Active'}</Badge></div>
          <div className="stack">
            <Field label="Business-wide AI mode">
              <Select value={mode} onChange={(event) => setMode(event.target.value as AIMode)}>
                <option value="approval">Approval required</option>
                <option value="draft">Draft only</option>
                <option value="autonomous">Autonomous low-risk</option>
                <option value="disabled">Disabled</option>
              </Select>
            </Field>
            <Button onClick={() => void saveMode()}>Save global mode</Button>
            <Button variant={business?.emergency_stopped ? 'secondary' : 'danger'} onClick={() => void toggleStop()}>{business?.emergency_stopped ? 'Resume all AI operations' : 'Emergency stop all AI operations'}</Button>
          </div>
        </GlassCard>
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Agent test console</h2><Badge tone="neutral">No unverified facts</Badge></div>
          <div className="stack">
            <Field label="Agent"><Select value={agentKey} onChange={(event) => setAgentKey(event.target.value)}>{agents.map((agent) => <option key={agent.key} value={agent.key}>{agent.name}</option>)}</Select></Field>
            <Field label="Test customer message"><Textarea value={input} onChange={(event) => setInput(event.target.value)} /></Field>
            <Button loading={loading} onClick={() => void execute()}>Execute grounded draft</Button>
          </div>
        </GlassCard>
      </div>
      {result && (
        <GlassCard className="card-padded" style={{ marginTop: 16 }}>
          <div className="card-title"><h2>Generated draft</h2><Badge tone={result.requires_approval ? 'warning' : 'success'}>{result.provider_used ? 'Configured AI provider' : 'Grounded fallback'}</Badge></div>
          <p style={{ whiteSpace: 'pre-wrap', lineHeight: 1.65 }}>{result.draft}</p>
          {result.sources.length > 0 && <p className="muted" style={{ marginTop: 14 }}>Sources: {result.sources.map((source) => source.filename).join(', ')}</p>}
        </GlassCard>
      )}
      <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Agent execution limits</h2></div>
        <div className="agent-list">
          {agents.map((agent) => <div className="agent-row" key={agent.key}><div><h3>{agent.name}</h3><p>{agent.description}</p></div><Badge tone={agent.enabled ? 'success' : 'neutral'}>{agent.enabled ? 'Enabled' : 'Disabled'}</Badge><Badge tone={agent.mode === 'autonomous' ? 'success' : 'warning'}>{agent.mode}</Badge><span className="muted">{Object.keys(agent.permissions || {}).length} permission groups</span></div>)}
        </div>
      </GlassCard>
    </motion.div>
  )
}
