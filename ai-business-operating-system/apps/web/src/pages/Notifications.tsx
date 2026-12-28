import { motion } from 'framer-motion'
import { CheckCheck, Plus } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api'
import { Badge, Button, EmptyState, ErrorMessage, Field, GlassCard, Input, PageHeader, Textarea } from '../components/ui'
import type { AppNotification } from '../types'

export default function Notifications() {
  const [notifications, setNotifications] = useState<AppNotification[]>([])
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = async () => {
    try {
      setNotifications(await api<AppNotification[]>('/notifications'))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load notifications')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  const markRead = async (notification: AppNotification) => {
    if (notification.read) return
    await api(`/notifications/${notification.id}/read`, { method: 'POST' })
    await load()
  }

  const readAll = async () => {
    await api('/notifications/read-all', { method: 'POST' })
    await load()
  }

  const create = async () => {
    setBusy(true)
    setError('')
    try {
      await api('/notifications', { method: 'POST', body: jsonBody({ title, body, type: 'info' }) })
      setTitle('')
      setBody('')
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to create notification')
    } finally {
      setBusy(false)
    }
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="Notifications" description="Owner alerts, automation events, escalations, and important customer activity." actions={<Button variant="secondary" onClick={() => void readAll()}><CheckCheck size={16} /> Mark all read</Button>} />
      <ErrorMessage message={error} />
      <div className="grid grid-2">
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Send owner notification</h2><Badge tone="info">Audit recorded</Badge></div>
          <div className="stack"><Field label="Title"><Input value={title} onChange={(event) => setTitle(event.target.value)} /></Field><Field label="Message"><Textarea value={body} onChange={(event) => setBody(event.target.value)} /></Field><Button disabled={!title} loading={busy} onClick={() => void create()}><Plus size={16} /> Create notification</Button></div>
        </GlassCard>
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Recent activity</h2><Badge>{notifications.filter((item) => !item.read).length} unread</Badge></div>
          {notifications.length === 0 ? <EmptyState title="No notifications" description="Important business events will appear here." /> : <div className="stack">{notifications.map((notification) => <button key={notification.id} className="conversation-item" onClick={() => void markRead(notification)}><div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}><strong>{notification.title}</strong><Badge tone={notification.read ? 'neutral' : 'info'}>{notification.read ? 'Read' : 'Unread'}</Badge></div><span>{notification.body}</span><small>{new Date(notification.created_at).toLocaleString()}</small></button>)}</div>}
        </GlassCard>
      </div>
    </motion.div>
  )
}
