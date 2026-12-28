import { motion } from 'framer-motion'
import { Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api'
import { Badge, Button, EmptyState, ErrorMessage, Field, GlassCard, Input, Modal, PageHeader, Select, Textarea, Toggle } from '../components/ui'
import type { Customer } from '../types'

const statuses = ['new_lead', 'interested', 'potential_buyer', 'existing_customer', 'returning_customer', 'completed_sale', 'lost_opportunity']

interface Identity {
  id: string
  channel: string
  external_id: string
  verified: boolean
}

interface Consent {
  id: string
  channel: string
  purpose: string
  granted: boolean
}

interface CustomerDetail {
  customer: Customer
  identities: Identity[]
  consents: Consent[]
}

const emptyForm = { name: '', email: '', phone: '', status: 'new_lead', tags: '', notes: '' }

export default function Crm({ pipeline = false, leads = false }: { pipeline?: boolean; leads?: boolean }) {
  const [customers, setCustomers] = useState<Customer[]>([])
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [editing, setEditing] = useState<Customer | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [form, setForm] = useState(emptyForm)
  const [detail, setDetail] = useState<CustomerDetail | null>(null)
  const [identity, setIdentity] = useState({ channel: 'website', external_id: '', verified: true })
  const [consent, setConsent] = useState({ channel: 'email', purpose: 'follow_up', granted: true })

  const load = async () => {
    try {
      const params = leads ? '?status=new_lead' : ''
      setCustomers(await api<Customer[]>(`/customers${params}`))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load customers')
    }
  }

  useEffect(() => {
    void load()
  }, [leads])

  const openCreate = () => {
    setEditing(null)
    setForm(emptyForm)
    setFormOpen(true)
  }

  const openEdit = (customer: Customer) => {
    setEditing(customer)
    setForm({ name: customer.name, email: customer.email || '', phone: customer.phone || '', status: customer.status, tags: customer.tags.join(', '), notes: customer.notes })
    setFormOpen(true)
  }

  const save = async () => {
    setBusy(true)
    setError('')
    try {
      const payload = { ...form, tags: form.tags.split(',').map((tag) => tag.trim()).filter(Boolean) }
      if (editing) await api(`/customers/${editing.id}`, { method: 'PATCH', body: jsonBody(payload) })
      else await api('/customers', { method: 'POST', body: jsonBody(payload) })
      setFormOpen(false)
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to save customer')
    } finally {
      setBusy(false)
    }
  }

  const remove = async (customer: Customer) => {
    if (!window.confirm(`Delete ${customer.name}?`)) return
    try {
      await api(`/customers/${customer.id}`, { method: 'DELETE' })
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to delete customer')
    }
  }

  const openDetail = async (customer: Customer) => {
    setDetail(await api<CustomerDetail>(`/customers/${customer.id}`))
  }

  const updateStatus = async (customer: Customer, status: string) => {
    try {
      await api(`/customers/${customer.id}`, { method: 'PATCH', body: jsonBody({ status }) })
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to update pipeline stage')
    }
  }

  const addIdentity = async () => {
    if (!detail) return
    setBusy(true)
    try {
      await api(`/customers/${detail.customer.id}/identities`, { method: 'POST', body: jsonBody(identity) })
      setDetail(await api<CustomerDetail>(`/customers/${detail.customer.id}`))
      setIdentity({ channel: 'website', external_id: '', verified: true })
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to add identity')
    } finally {
      setBusy(false)
    }
  }

  const addConsent = async () => {
    if (!detail) return
    setBusy(true)
    try {
      await api(`/customers/${detail.customer.id}/consents`, { method: 'POST', body: jsonBody(consent) })
      setDetail(await api<CustomerDetail>(`/customers/${detail.customer.id}`))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to record consent')
    } finally {
      setBusy(false)
    }
  }

  const filtered = customers.filter((customer) => `${customer.name} ${customer.email || ''} ${customer.phone || ''}`.toLowerCase().includes(search.toLowerCase()))
  const title = pipeline ? 'Sales Pipeline' : leads ? 'Lead Management' : 'Customer CRM'

  if (pipeline) {
    return (
      <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
        <PageHeader title={title} description="Move verified customer records through each sales stage without uncertain identity merging." actions={<Button onClick={openCreate}><Plus size={16} /> New customer</Button>} />
        <ErrorMessage message={error} />
        <div className="kanban">
          {statuses.map((status) => (
            <div className="kanban-column" key={status}><h3>{status.replaceAll('_', ' ')} ({customers.filter((customer) => customer.status === status).length})</h3>
              {customers.filter((customer) => customer.status === status).map((customer) => <div className="kanban-card" key={customer.id}><strong>{customer.name}</strong><p>{customer.email || customer.phone || 'No contact details'}</p><Select value={customer.status} onChange={(event) => void updateStatus(customer, event.target.value)}>{statuses.map((option) => <option key={option} value={option}>{option.replaceAll('_', ' ')}</option>)}</Select><Button variant="ghost" onClick={() => void openDetail(customer)}>View record</Button></div>)}
            </div>
          ))}
        </div>
        <CustomerFormModal open={formOpen} editing={editing} form={form} setForm={setForm} onClose={() => setFormOpen(false)} onSave={() => void save()} busy={busy} />
        <CustomerDetailModal detail={detail} onClose={() => setDetail(null)} identity={identity} setIdentity={setIdentity} consent={consent} setConsent={setConsent} onAddIdentity={() => void addIdentity()} onAddConsent={() => void addConsent()} busy={busy} />
      </motion.div>
    )
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title={title} description={leads ? 'Qualify new leads and move them into an active sales stage.' : 'Customer records, preferences, notes, verified identities, and consent in one place.'} actions={<><div className="glass-input" style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 12px' }}><Search size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search customers" style={{ border: 0, outline: 0, background: 'transparent', color: 'inherit', minWidth: 160 }} /></div><Button onClick={openCreate}><Plus size={16} /> New customer</Button></>} />
      <ErrorMessage message={error} />
      <GlassCard className="card-padded">
        {filtered.length === 0 ? <EmptyState title="No customers found" description="Create a customer record or change your search." /> : <div className="table-wrap"><table><thead><tr><th>Name</th><th>Contact</th><th>Status</th><th>Tags</th><th>Actions</th></tr></thead><tbody>
          {filtered.map((customer) => <tr key={customer.id}><td><strong>{customer.name}</strong><p className="muted">{customer.notes || 'No notes'}</p></td><td>{customer.email || customer.phone || '—'}</td><td><Badge tone={customer.status === 'completed_sale' ? 'success' : customer.status === 'lost_opportunity' ? 'danger' : 'info'}>{customer.status.replaceAll('_', ' ')}</Badge></td><td>{customer.tags.join(', ') || '—'}</td><td><div className="row-actions">{leads && <Button variant="secondary" onClick={() => void updateStatus(customer, 'interested')}>Qualify</Button>}<Button variant="ghost" onClick={() => void openDetail(customer)}>View</Button><Button variant="ghost" onClick={() => openEdit(customer)}><Pencil size={15} /></Button><Button variant="ghost" onClick={() => void remove(customer)}><Trash2 size={15} /></Button></div></td></tr>)}
        </tbody></table></div>}
      </GlassCard>
      <CustomerFormModal open={formOpen} editing={editing} form={form} setForm={setForm} onClose={() => setFormOpen(false)} onSave={() => void save()} busy={busy} />
      <CustomerDetailModal detail={detail} onClose={() => setDetail(null)} identity={identity} setIdentity={setIdentity} consent={consent} setConsent={setConsent} onAddIdentity={() => void addIdentity()} onAddConsent={() => void addConsent()} busy={busy} />
    </motion.div>
  )
}

function CustomerFormModal({ open, editing, form, setForm, onClose, onSave, busy }: { open: boolean; editing: Customer | null; form: typeof emptyForm; setForm: (form: typeof emptyForm) => void; onClose: () => void; onSave: () => void; busy: boolean }) {
  return <Modal open={open} title={editing ? 'Edit customer' : 'New customer'} onClose={onClose}><div className="form-grid">
    <Field label="Name"><Input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></Field>
    <Field label="Status"><Select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value })}>{statuses.map((status) => <option key={status} value={status}>{status.replaceAll('_', ' ')}</option>)}</Select></Field>
    <Field label="Email"><Input type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></Field>
    <Field label="Phone"><Input value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} /></Field>
    <Field label="Tags" hint="Comma-separated"><Input value={form.tags} onChange={(event) => setForm({ ...form, tags: event.target.value })} /></Field>
    <Field label="Notes"><Textarea value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} /></Field>
    <div className="full"><Button disabled={!form.name} loading={busy} onClick={onSave}>Save customer</Button></div>
  </div></Modal>
}

function CustomerDetailModal({ detail, onClose, identity, setIdentity, consent, setConsent, onAddIdentity, onAddConsent, busy }: { detail: CustomerDetail | null; onClose: () => void; identity: { channel: string; external_id: string; verified: boolean }; setIdentity: (value: typeof identity) => void; consent: { channel: string; purpose: string; granted: boolean }; setConsent: (value: typeof consent) => void; onAddIdentity: () => void; onAddConsent: () => void; busy: boolean }) {
  return <Modal open={Boolean(detail)} title={detail?.customer.name || 'Customer'} onClose={onClose}>{detail && <div className="stack">
    <p className="muted">{detail.customer.email || detail.customer.phone || 'No contact details'} · {detail.customer.status.replaceAll('_', ' ')}</p>
    <div><h3>Verified channel identities</h3><div className="stack" style={{ marginTop: 8 }}>{detail.identities.map((item) => <div key={item.id}><Badge tone={item.verified ? 'success' : 'warning'}>{item.channel}</Badge> <span className="muted">{item.external_id}</span></div>)}</div></div>
    <div className="form-grid"><Field label="Identity channel"><Select value={identity.channel} onChange={(event) => setIdentity({ ...identity, channel: event.target.value })}>{['website', 'whatsapp', 'instagram', 'facebook', 'telegram', 'email'].map((channel) => <option key={channel}>{channel}</option>)}</Select></Field><Field label="External identifier"><Input value={identity.external_id} onChange={(event) => setIdentity({ ...identity, external_id: event.target.value })} /></Field></div>
    <Toggle checked={identity.verified} onChange={(verified) => setIdentity({ ...identity, verified })} label="Verified platform identifier" />
    <Button variant="secondary" disabled={!identity.external_id} loading={busy} onClick={onAddIdentity}>Add identity</Button>
    <div><h3>Consent records</h3><div className="stack" style={{ marginTop: 8 }}>{detail.consents.map((item) => <div key={item.id}><Badge tone={item.granted ? 'success' : 'danger'}>{item.purpose}</Badge> <span className="muted">{item.channel} · {item.granted ? 'granted' : 'revoked'}</span></div>)}</div></div>
    <div className="form-grid"><Field label="Consent channel"><Select value={consent.channel} onChange={(event) => setConsent({ ...consent, channel: event.target.value })}>{['email', 'whatsapp', 'telegram', 'phone'].map((channel) => <option key={channel}>{channel}</option>)}</Select></Field><Field label="Purpose"><Select value={consent.purpose} onChange={(event) => setConsent({ ...consent, purpose: event.target.value })}><option value="follow_up">follow_up</option><option value="voice_call">voice_call</option><option value="marketing">marketing</option></Select></Field></div>
    <Toggle checked={consent.granted} onChange={(granted) => setConsent({ ...consent, granted })} label="Consent granted" />
    <Button onClick={onAddConsent} loading={busy}>Record consent</Button>
  </div>}</Modal>
}
