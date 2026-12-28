import { motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api'
import { Badge, Button, ErrorMessage, GlassCard, PageHeader, Select, Toggle } from '../components/ui'
import type { Agent, AIMode } from '../types'

export default function Agents() {
  const [agents, setAgents] = useState<Agent[]>([])
  const [error, setError] = useState('')
  const [saving, setSaving] = useState('')

  const load = async () => {
    try {
      setAgents(await api<Agent[]>('/agents'))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load agents')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  const update = (key: string, patch: Partial<Agent>) => {
    setAgents((current) => current.map((agent) => agent.key === key ? { ...agent, ...patch } : agent))
  }

  const save = async (agent: Agent) => {
    setSaving(agent.key)
    setError('')
    try {
      const updated = await api<Agent>(`/agents/${agent.key}`, { method: 'PATCH', body: jsonBody({ mode: agent.mode, enabled: agent.enabled, permissions: agent.permissions }) })
      update(agent.key, updated)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to save agent')
    } finally {
      setSaving('')
    }
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="AI Agent Management" description="Set independent permissions and execution modes for each specialist agent." />
      <ErrorMessage message={error} />
      <GlassCard className="card-padded">
        <div className="agent-list">
          {agents.map((agent) => (
            <div className="agent-row" key={agent.key}>
              <div><h3>{agent.name}</h3><p>{agent.description}</p><div style={{ marginTop: 8 }}><Badge tone={agent.enabled ? 'success' : 'neutral'}>{agent.enabled ? 'Enabled' : 'Disabled'}</Badge></div></div>
              <Select value={agent.mode} onChange={(event) => update(agent.key, { mode: event.target.value as AIMode })}>
                <option value="approval">Approval</option><option value="draft">Draft</option><option value="autonomous">Autonomous</option><option value="disabled">Disabled</option>
              </Select>
              <Toggle checked={agent.enabled} onChange={(enabled) => update(agent.key, { enabled })} label="Enabled" />
              <Button loading={saving === agent.key} onClick={() => void save(agent)}>Save agent</Button>
            </div>
          ))}
        </div>
      </GlassCard>
    </motion.div>
  )
}
