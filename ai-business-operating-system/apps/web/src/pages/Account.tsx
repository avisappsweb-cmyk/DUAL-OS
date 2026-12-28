import { motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, jsonBody } from '../api'
import { useAuth } from '../auth'
import { Badge, Button, ErrorMessage, Field, GlassCard, Input, PageHeader, Select } from '../components/ui'
import type { User } from '../types'

export default function Account() {
  const { user, business, businesses, selectBusiness, logout, refresh } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState(user?.name || '')
  const [email, setEmail] = useState(user?.email || '')
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (user) {
      setName(user.name)
      setEmail(user.email)
    }
  }, [user])

  const saveProfile = async () => {
    setBusy(true)
    setError('')
    setMessage('')
    try {
      await api<User>('/auth/profile', { method: 'PUT', body: jsonBody({ name, email }) })
      await refresh()
      setMessage('Profile updated')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to update profile')
    } finally {
      setBusy(false)
    }
  }

  const changePassword = async () => {
    setError('')
    setMessage('')
    if (newPassword !== confirmPassword) {
      setError('New passwords do not match')
      return
    }
    setBusy(true)
    try {
      await api('/auth/password', { method: 'PUT', body: jsonBody({ current_password: currentPassword, new_password: newPassword }) })
      setCurrentPassword('')
      setNewPassword('')
      setConfirmPassword('')
      setMessage('Password updated')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to change password')
    } finally {
      setBusy(false)
    }
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="Account Management" description="Manage your identity, password, active workspace, and session." />
      <ErrorMessage message={error} />
      {message && <GlassCard className="card-padded" style={{ marginBottom: 16 }}><Badge tone="success">{message}</Badge></GlassCard>}
      <div className="grid grid-2">
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Profile</h2><Badge tone="info">{user?.email}</Badge></div>
          <div className="stack"><Field label="Name"><Input value={name} onChange={(event) => setName(event.target.value)} /></Field><Field label="Email"><Input type="email" value={email} onChange={(event) => setEmail(event.target.value)} /></Field><Button loading={busy} onClick={() => void saveProfile()}>Save profile</Button></div>
        </GlassCard>
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Change password</h2><Badge tone="warning">Minimum 12 characters</Badge></div>
          <div className="stack"><Field label="Current password"><Input type="password" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} /></Field><Field label="New password"><Input type="password" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} /></Field><Field label="Confirm new password"><Input type="password" value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} /></Field><Button disabled={!currentPassword || newPassword.length < 12} loading={busy} onClick={() => void changePassword()}>Update password</Button></div>
        </GlassCard>
      </div>
      <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Workspace & session</h2><Badge tone="success">Secure session</Badge></div>
        <div className="form-grid"><Field label="Active business"><Select value={business?.id} onChange={(event) => void selectBusiness(event.target.value)}>{businesses.map((item) => <option key={item.business_id} value={item.business_id}>{item.name} · {item.role}</option>)}</Select></Field><Field label="Sign out"><Button variant="danger" onClick={() => void logout().then(() => navigate('/'))}>Sign out of this session</Button></Field></div>
        <p className="muted" style={{ marginTop: 16 }}>Sessions use HttpOnly cookies and CSRF validation. Integration credentials are encrypted separately and are never included in account responses.</p>
      </GlassCard>
    </motion.div>
  )
}
