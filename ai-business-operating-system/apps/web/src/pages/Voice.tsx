import { motion } from 'framer-motion'
import { Phone, PhoneOff, Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api'
import { Badge, Button, ErrorMessage, Field, GlassCard, Input, PageHeader, Select, Toggle } from '../components/ui'
import type { Call, Customer } from '../types'

interface BlockedNumber {
  id: string
  phone: string
  reason: string
}

export default function Voice() {
  const [calls, setCalls] = useState<Call[]>([])
  const [customers, setCustomers] = useState<Customer[]>([])
  const [blocked, setBlocked] = useState<BlockedNumber[]>([])
  const [customerId, setCustomerId] = useState('')
  const [phone, setPhone] = useState('')
  const [scheduledFor, setScheduledFor] = useState('')
  const [consent, setConsent] = useState(false)
  const [blockedPhone, setBlockedPhone] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [livekitStatus, setLivekitStatus] = useState('')

  const load = async () => {
    try {
      const [callItems, customerItems, blockedItems] = await Promise.all([
        api<Call[]>('/calls'), api<Customer[]>('/customers'), api<BlockedNumber[]>('/do-not-call')
      ])
      setCalls(callItems)
      setCustomers(customerItems)
      setBlocked(blockedItems)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load voice centre')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  const selectCustomer = (id: string) => {
    setCustomerId(id)
    const customer = customers.find((item) => item.id === id)
    if (customer?.phone) setPhone(customer.phone)
  }

  const createCall = async () => {
    setBusy(true)
    setError('')
    try {
      await api('/calls', { method: 'POST', body: jsonBody({ customer_id: customerId, phone, scheduled_for: scheduledFor ? new Date(scheduledFor).toISOString() : null, consent_verified: consent }) })
      setCustomerId('')
      setPhone('')
      setScheduledFor('')
      setConsent(false)
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to schedule call')
    } finally {
      setBusy(false)
    }
  }

  const startCall = async (call: Call) => {
    setBusy(true)
    setError('')
    try {
      await api(`/calls/${call.id}/start`, { method: 'POST' })
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to start call')
    } finally {
      setBusy(false)
    }
  }

  const completeCall = async (call: Call) => {
    await api(`/calls/${call.id}`, { method: 'PATCH', body: jsonBody({ status: 'completed', duration_seconds: call.duration_seconds, outcome: 'completed' }) })
    await load()
  }

  const addBlocked = async () => {
    setBusy(true)
    try {
      await api('/do-not-call', { method: 'POST', body: jsonBody({ phone: blockedPhone, reason: 'opt_out' }) })
      setBlockedPhone('')
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to add do-not-call entry')
    } finally {
      setBusy(false)
    }
  }

  const removeBlocked = async (id: string) => {
    await api(`/do-not-call/${id}`, { method: 'DELETE' })
    await load()
  }

  const testLivekit = async () => {
    setBusy(true)
    setLivekitStatus('')
    try {
      await api('/livekit/token', { method: 'POST', body: jsonBody({ identity: `owner-${Date.now()}`, room: `owner-check-${Date.now()}`, name: 'Owner check' }) })
      setLivekitStatus('LiveKit credentials are configured and a short-lived room token was issued.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'LiveKit is not configured')
    } finally {
      setBusy(false)
    }
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="Voice Calling Centre" description="Schedule consented calls, enforce do-not-call rules, and never place a call without a configured telephony provider." />
      <ErrorMessage message={error} />
      <div className="grid grid-2">
        <GlassCard className="card-padded">
          <div className="card-title"><h2>New call campaign item</h2><Badge tone="warning">Consent required</Badge></div>
          <div className="form-stack">
            <Field label="Customer"><Select value={customerId} onChange={(event) => selectCustomer(event.target.value)}><option value="">Select customer</option>{customers.map((customer) => <option key={customer.id} value={customer.id}>{customer.name}</option>)}</Select></Field>
            <Field label="Phone number"><Input value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="+15551234567" /></Field>
            <Field label="Schedule for later" hint="Leave empty to start immediately after creation."><Input type="datetime-local" value={scheduledFor} onChange={(event) => setScheduledFor(event.target.value)} /></Field>
            <Toggle checked={consent} onChange={setConsent} label="I verified voice-call consent" />
            <Button disabled={!customerId || !phone} loading={busy} onClick={() => void createCall()}><Plus size={16} /> Schedule call</Button>
          </div>
        </GlassCard>
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Voice infrastructure</h2><Badge tone={livekitStatus ? 'success' : 'neutral'}>{livekitStatus ? 'LiveKit ready' : 'Provider required'}</Badge></div>
          <p className="muted">Outgoing PSTN calls use a configured programmable voice provider. LiveKit issues secure real-time room tokens; recording remains disabled unless explicitly authorised.</p>
          <div className="stack" style={{ marginTop: 16 }}>
            <Button variant="secondary" loading={busy} onClick={() => void testLivekit()}>Test LiveKit configuration</Button>
            {livekitStatus && <p className="muted">{livekitStatus}</p>}
          </div>
        </GlassCard>
      </div>
      <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Call history</h2><Badge>{calls.length}</Badge></div>
        <div className="table-wrap"><table><thead><tr><th>Customer</th><th>Phone</th><th>Status</th><th>Schedule</th><th>Duration</th><th>Actions</th></tr></thead><tbody>
          {calls.map((call) => {
            const customer = customers.find((item) => item.id === call.customer_id)
            const future = call.scheduled_for && new Date(call.scheduled_for) > new Date()
            return <tr key={call.id}><td>{customer?.name || 'Customer'}</td><td>{call.phone}</td><td><Badge tone={call.status === 'completed' ? 'success' : call.status === 'failed' ? 'danger' : 'warning'}>{call.status}</Badge></td><td>{call.scheduled_for ? new Date(call.scheduled_for).toLocaleString() : 'Immediate'}</td><td>{call.duration_seconds}s</td><td><div className="row-actions">{!future && call.status !== 'completed' && <Button variant="secondary" loading={busy} onClick={() => void startCall(call)}><Phone size={15} /> Start</Button>}{call.status !== 'completed' && <Button variant="ghost" onClick={() => void completeCall(call)}><PhoneOff size={15} /> Complete</Button>}</div></td></tr>
          })}
        </tbody></table></div>
      </GlassCard>
      <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Do-not-call list</h2><Badge tone="danger">Always enforced</Badge></div>
        <div className="form-grid" style={{ marginBottom: 16 }}><Field label="Phone number"><Input value={blockedPhone} onChange={(event) => setBlockedPhone(event.target.value)} placeholder="+15551234567" /></Field><div style={{ alignSelf: 'end' }}><Button variant="danger" disabled={!blockedPhone} loading={busy} onClick={() => void addBlocked()}>Add opt-out</Button></div></div>
        <div className="stack">{blocked.map((item) => <div key={item.id} className="conversation-item"><strong>{item.phone}</strong><span>{item.reason}</span><Button variant="ghost" onClick={() => void removeBlocked(item.id)}>Remove</Button></div>)}</div>
      </GlassCard>
    </motion.div>
  )
}
