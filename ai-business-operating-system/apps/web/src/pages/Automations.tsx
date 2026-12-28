import { motion } from 'framer-motion'
import { Play, Plus, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api'
import { Badge, Button, EmptyState, ErrorMessage, Field, GlassCard, Input, Modal, PageHeader, Select, Textarea, Toggle } from '../components/ui'
import type { Automation, WorkflowRun } from '../types'

const triggerTypes = ['message.received', 'email.received', 'quotation.requested', 'purchase.completed', 'follow_up.due', 'human_transfer.requested', 'manual']
const actionTypes = ['ai.reply', 'ai.classify', 'crm.update', 'notification.send', 'follow_up.schedule', 'transfer.human', 'quotation.create']

const emptyAutomation = { name: '', trigger_type: 'message.received', action_type: 'notification.send', trigger_config: '{}', action_config: '{"title":"New customer activity"}', enabled: true }

export default function Automations() {
  const [automations, setAutomations] = useState<Automation[]>([])
  const [runs, setRuns] = useState<WorkflowRun[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [createOpen, setCreateOpen] = useState(false)
  const [form, setForm] = useState(emptyAutomation)
  const [runAutomation, setRunAutomation] = useState<Automation | null>(null)
  const [payload, setPayload] = useState('{}')

  const load = async () => {
    try {
      const [items, runItems] = await Promise.all([api<Automation[]>('/automations'), api<WorkflowRun[]>('/automations/runs')])
      setAutomations(items)
      setRuns(runItems)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load automations')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  const create = async () => {
    setBusy(true)
    setError('')
    try {
      const triggerConfig = JSON.parse(form.trigger_config)
      const actionConfig = JSON.parse(form.action_config)
      await api('/automations', { method: 'POST', body: jsonBody({ name: form.name, trigger_type: form.trigger_type, action_type: form.action_type, trigger_config: triggerConfig, action_config: actionConfig, enabled: form.enabled }) })
      setCreateOpen(false)
      setForm(emptyAutomation)
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Invalid automation configuration')
    } finally {
      setBusy(false)
    }
  }

  const toggle = async (automation: Automation) => {
    await api(`/automations/${automation.id}`, { method: 'PATCH', body: jsonBody({ name: automation.name, trigger_type: automation.trigger_type, action_type: automation.action_type, trigger_config: automation.trigger_config, action_config: automation.action_config, enabled: !automation.enabled }) })
    await load()
  }

  const remove = async (automation: Automation) => {
    if (!window.confirm(`Delete ${automation.name}?`)) return
    try {
      await api(`/automations/${automation.id}`, { method: 'DELETE' })
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to delete automation')
    }
  }

  const run = async () => {
    if (!runAutomation) return
    setBusy(true)
    setError('')
    try {
      await api(`/automations/${runAutomation.id}/run`, { method: 'POST', body: jsonBody({ trigger_type: 'manual', payload: JSON.parse(payload) }) })
      setRunAutomation(null)
      setPayload('{}')
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to run automation')
    } finally {
      setBusy(false)
    }
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="Automation Builder" description="Create event-driven business workflows with persisted runs, retries, and error logs." actions={<Button onClick={() => setCreateOpen(true)}><Plus size={16} /> New workflow</Button>} />
      <ErrorMessage message={error} />
      <GlassCard className="card-padded">
        <div className="card-title"><h2>Workflows</h2><Badge>{automations.length}</Badge></div>
        <div className="agent-list">
          {automations.map((automation) => <div className="agent-row" key={automation.id}>
            <div><h3>{automation.name}</h3><p><Badge tone="info">{automation.trigger_type}</Badge> → <Badge tone="neutral">{automation.action_type}</Badge></p><p>{JSON.stringify(automation.action_config)}</p></div>
            <Toggle checked={automation.enabled} onChange={() => void toggle(automation)} label={automation.enabled ? 'Enabled' : 'Disabled'} />
            <Badge tone={automation.enabled ? 'success' : 'neutral'}>{automation.enabled ? 'Active' : 'Paused'}</Badge>
            <div className="row-actions"><Button variant="secondary" onClick={() => { setRunAutomation(automation); setPayload('{}') }}><Play size={15} /> Run</Button><Button variant="ghost" onClick={() => void remove(automation)}><Trash2 size={15} /></Button></div>
          </div>)}
          {automations.length === 0 && <EmptyState title="No workflows yet" description="Create a workflow to automate a repeatable business process." />}
        </div>
      </GlassCard>
      <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Execution history</h2><Badge>{runs.length}</Badge></div>
        <div className="table-wrap"><table><thead><tr><th>Workflow</th><th>Status</th><th>Attempts</th><th>Started</th><th>Error</th></tr></thead><tbody>
          {runs.map((run) => <tr key={run.id}><td>{automations.find((item) => item.id === run.automation_id)?.name || run.automation_id}</td><td><Badge tone={run.status === 'succeeded' ? 'success' : run.status === 'failed' ? 'danger' : 'warning'}>{run.status}</Badge></td><td>{run.attempts}</td><td>{new Date(run.created_at).toLocaleString()}</td><td>{run.error || '—'}</td></tr>)}
        </tbody></table></div>
      </GlassCard>
      <Modal open={createOpen} title="New workflow" onClose={() => setCreateOpen(false)}>
        <div className="form-stack">
          <Field label="Workflow name"><Input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} placeholder="When a customer writes in, notify the owner" /></Field>
          <div className="form-grid"><Field label="When"><Select value={form.trigger_type} onChange={(event) => setForm({ ...form, trigger_type: event.target.value })}>{triggerTypes.map((type) => <option key={type}>{type}</option>)}</Select></Field><Field label="Then"><Select value={form.action_type} onChange={(event) => setForm({ ...form, action_type: event.target.value })}>{actionTypes.map((type) => <option key={type}>{type}</option>)}</Select></Field></div>
          <Field label="Trigger config JSON" hint="Optional filters such as channel or customer_id."><Textarea value={form.trigger_config} onChange={(event) => setForm({ ...form, trigger_config: event.target.value })} /></Field>
          <Field label="Action config JSON" hint="Action-specific settings. AI replies default to the customer support agent."><Textarea value={form.action_config} onChange={(event) => setForm({ ...form, action_config: event.target.value })} /></Field>
          <Toggle checked={form.enabled} onChange={(enabled) => setForm({ ...form, enabled })} label="Enabled" />
          <Button disabled={!form.name} loading={busy} onClick={() => void create()}>Create workflow</Button>
        </div>
      </Modal>
      <Modal open={Boolean(runAutomation)} title={`Run ${runAutomation?.name || 'workflow'}`} onClose={() => setRunAutomation(null)}>
        <div className="form-stack"><Field label="Trigger payload JSON" hint="For AI replies, include conversation_id. For CRM updates, include customer_id."><Textarea value={payload} onChange={(event) => setPayload(event.target.value)} /></Field><Button loading={busy} onClick={() => void run()}>Run workflow</Button></div>
      </Modal>
    </motion.div>
  )
}
