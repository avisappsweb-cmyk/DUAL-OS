import { motion } from 'framer-motion'
import { RefreshCw, Send, UserCheck } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { api, jsonBody } from '../api'
import { Badge, Button, EmptyState, ErrorMessage, Field, GlassCard, Input, Modal, PageHeader, Select, Textarea } from '../components/ui'
import type { Conversation, Customer, Integration, Message } from '../types'

const channelNames: Record<string, string> = { whatsapp: 'WhatsApp', instagram: 'Instagram', facebook: 'Facebook', email: 'Email', website: 'Website chat', telegram: 'Telegram' }

export default function Inbox({ channel, email = false }: { channel?: string; email?: boolean }) {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [selected, setSelected] = useState<Conversation | null>(null)
  const [messages, setMessages] = useState<Message[]>([])
  const [customers, setCustomers] = useState<Customer[]>([])
  const [reply, setReply] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [createOpen, setCreateOpen] = useState(false)
  const [customerId, setCustomerId] = useState('')
  const [newChannel, setNewChannel] = useState(channel || 'website')
  const [subject, setSubject] = useState('')
  const endRef = useRef<HTMLDivElement>(null)
  const title = email ? 'Email Management' : channel ? channelNames[channel] : 'Unified Customer Inbox'

  const loadConversations = async (selectFirst = false) => {
    const query = channel ? `?channel=${channel}` : ''
    const items = await api<Conversation[]>(`/conversations${query}`)
    setConversations(items)
    if (selectFirst && items[0]) await selectConversation(items[0])
    return items
  }

  const selectConversation = async (conversation: Conversation) => {
    setSelected(conversation)
    setMessages(await api<Message[]>(`/conversations/${conversation.id}/messages`))
    setReply('')
    setError('')
  }

  const load = async () => {
    setError('')
    try {
      const items = await loadConversations(true)
      if (!items.length) setSelected(null)
      if (!channel) setCustomers(await api<Customer[]>('/customers'))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load inbox')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    setLoading(true)
    void load()
  }, [channel])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const createConversation = async () => {
    setBusy(true)
    setError('')
    try {
      const created = await api<Conversation>('/conversations', { method: 'POST', body: jsonBody({ customer_id: customerId, channel: newChannel, subject }) })
      setCreateOpen(false)
      setCustomerId('')
      setSubject('')
      await loadConversations()
      await selectConversation(created)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to create conversation')
    } finally {
      setBusy(false)
    }
  }

  const createDraft = async (body: string) => api<Message>(`/conversations/${selected?.id}/messages`, { method: 'POST', body: jsonBody({ body, agent_key: 'customer_support' }) })

  const saveDraft = async () => {
    if (!selected || !reply.trim()) return
    setBusy(true)
    try {
      await createDraft(reply.trim())
      setReply('')
      setMessages(await api<Message[]>(`/conversations/${selected.id}/messages`))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to save draft')
    } finally {
      setBusy(false)
    }
  }

  const approve = async (message: Message) => {
    if (!selected) return false
    setBusy(true)
    try {
      await api(`/conversations/${selected.id}/messages/${message.id}/approve`, { method: 'POST' })
      setMessages(await api<Message[]>(`/conversations/${selected.id}/messages`))
      return true
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to send message')
      return false
    } finally {
      setBusy(false)
    }
  }

  const sendReply = async () => {
    if (!selected || !reply.trim()) return
    setBusy(true)
    try {
      const draft = await createDraft(reply.trim())
      const sent = await approve(draft)
      if (sent) setReply('')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to send reply')
    } finally {
      setBusy(false)
    }
  }

  const aiDraft = async () => {
    if (!selected) return
    const lastInbound = [...messages].reverse().find((message) => message.direction === 'inbound')
    const prompt = reply.trim() || lastInbound?.body
    if (!prompt) {
      setError('Write a prompt or select a conversation with an inbound message')
      return
    }
    setBusy(true)
    try {
      const result = await api<{ draft: string }>(`/conversations/${selected.id}/ai-reply`, { method: 'POST', body: jsonBody({ body: prompt, agent_key: 'customer_support' }) })
      setReply(result.draft)
      setMessages(await api<Message[]>(`/conversations/${selected.id}/messages`))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to generate AI draft')
    } finally {
      setBusy(false)
    }
  }

  const transfer = async () => {
    if (!selected) return
    await api(`/conversations/${selected.id}/transfer`, { method: 'POST' })
    const updated = { ...selected, status: 'transferred' }
    setSelected(updated)
    setConversations((current) => current.map((item) => item.id === updated.id ? updated : item))
  }

  const syncEmail = async () => {
    setBusy(true)
    setError('')
    try {
      const integrations = await api<Integration[]>('/integrations')
      const integration = integrations.find((item) => ['imap_smtp', 'gmail', 'outlook'].includes(item.key) && item.status === 'connected')
      if (!integration) throw new Error('Connect Gmail, Outlook, or IMAP/SMTP before syncing email')
      await api(`/integrations/${integration.key}/sync`, { method: 'POST' })
      await loadConversations()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Email sync failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader
        title={title}
        description={email ? 'Synchronize authorised email, classify enquiries, and approve replies.' : 'One customer conversation across every authorised channel.'}
        actions={<><Button variant="secondary" onClick={() => void load()}><RefreshCw size={16} /> Refresh</Button>{email ? <Button onClick={() => void syncEmail()} loading={busy}>Sync email</Button> : <Button onClick={() => setCreateOpen(true)}>New conversation</Button>}</>}
      />
      <ErrorMessage message={error} />
      <div className="inbox-layout">
        <GlassCard className="conversation-panel">
          <div className="card-title"><h2>Conversations</h2><Badge>{conversations.length}</Badge></div>
          <div className="conversation-list">
            {loading && <p className="muted">Loading conversations…</p>}
            {!loading && conversations.length === 0 && <EmptyState title="No conversations" description="New customer messages will appear here." />}
            {conversations.map((item) => (
              <button key={item.id} className={`conversation-item ${selected?.id === item.id ? 'active' : ''}`} onClick={() => void selectConversation(item)}>
                <strong>{item.customer_name}</strong><span>{item.last_message || item.subject}</span><Badge tone={item.status === 'transferred' ? 'warning' : 'neutral'}>{item.channel}</Badge>
              </button>
            ))}
          </div>
        </GlassCard>
        <GlassCard className="message-panel">
          {selected ? (
            <>
              <div className="card-title"><div><h2>{selected.customer_name}</h2><p className="muted">{selected.subject}</p></div><Button variant="secondary" onClick={() => void transfer()}><UserCheck size={16} /> Transfer</Button></div>
              <div className="message-history">
                {messages.map((message) => (
                  <div key={message.id} className={`message-bubble ${message.direction}`}>
                    {message.body}
                    <div className="message-meta"><Badge tone={message.status === 'sent' ? 'success' : message.status === 'failed' ? 'danger' : 'warning'}>{message.status}</Badge><span>{new Date(message.created_at).toLocaleString()}</span>{message.direction === 'outbound' && message.status !== 'sent' && <Button variant="ghost" onClick={() => void approve(message)}>Approve & send</Button>}</div>
                    {message.error && <p className="error-message" style={{ marginTop: 8 }}>{message.error}</p>}
                  </div>
                ))}
                <div ref={endRef} />
              </div>
              <div className="composer">
                <Textarea value={reply} onChange={(event) => setReply(event.target.value)} placeholder="Write a reply or generate a grounded AI draft…" />
                <div className="composer-actions"><Button variant="secondary" onClick={() => void aiDraft()} loading={busy}>Generate AI draft</Button><Button variant="secondary" onClick={() => void saveDraft()} disabled={!reply.trim()}>Save draft</Button><Button onClick={() => void sendReply()} disabled={!reply.trim()}><Send size={15} /> Send reply</Button></div>
              </div>
            </>
          ) : <EmptyState title="Select a conversation" description="Choose a customer conversation to read messages and manage replies." />}
        </GlassCard>
      </div>
      <Modal open={createOpen} title="New conversation" onClose={() => setCreateOpen(false)}>
        <div className="form-stack">
          <Field label="Customer"><Select value={customerId} onChange={(event) => setCustomerId(event.target.value)}><option value="">Select customer</option>{customers.map((customer) => <option key={customer.id} value={customer.id}>{customer.name}</option>)}</Select></Field>
          <Field label="Channel"><Select value={newChannel} onChange={(event) => setNewChannel(event.target.value)}><option value="website">Website chat</option><option value="whatsapp">WhatsApp</option><option value="instagram">Instagram</option><option value="facebook">Facebook</option><option value="email">Email</option><option value="telegram">Telegram</option></Select></Field>
          <Field label="Subject"><Input value={subject} onChange={(event) => setSubject(event.target.value)} placeholder="Optional subject" /></Field>
          <Button disabled={!customerId} loading={busy} onClick={() => void createConversation()}>Create conversation</Button>
        </div>
      </Modal>
    </motion.div>
  )
}
