import { motion } from 'framer-motion'
import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api'
import { Badge, Button, ErrorMessage, Field, GlassCard, Input, Modal, PageHeader, Toggle } from '../components/ui'
import type { Integration } from '../types'

interface FieldDef {
  key: string
  label: string
  secret?: boolean
  boolean?: boolean
  placeholder?: string
}

const definitions: Record<string, { config: FieldDef[]; credentials: FieldDef[] }> = {
  whatsapp: { config: [{ key: 'phone_number_id', label: 'WhatsApp phone number ID' }, { key: 'verify_token', label: 'Webhook verify token' }], credentials: [{ key: 'access_token', label: 'Cloud API access token', secret: true }, { key: 'app_secret', label: 'App secret for webhook signatures', secret: true }] },
  instagram: { config: [{ key: 'ig_user_id', label: 'Instagram user ID' }, { key: 'verify_token', label: 'Webhook verify token' }], credentials: [{ key: 'access_token', label: 'Meta access token', secret: true }, { key: 'app_secret', label: 'App secret', secret: true }] },
  facebook: { config: [{ key: 'page_id', label: 'Facebook Page ID' }, { key: 'verify_token', label: 'Webhook verify token' }], credentials: [{ key: 'access_token', label: 'Meta access token', secret: true }, { key: 'app_secret', label: 'App secret', secret: true }] },
  telegram: { config: [{ key: 'webhook_secret', label: 'Webhook secret' }], credentials: [{ key: 'bot_token', label: 'Bot token', secret: true }] },
  imap_smtp: { config: [{ key: 'imap_host', label: 'IMAP host' }, { key: 'imap_port', label: 'IMAP port', placeholder: '993' }, { key: 'imap_ssl', label: 'IMAP SSL', boolean: true }, { key: 'smtp_host', label: 'SMTP host' }, { key: 'smtp_port', label: 'SMTP port', placeholder: '465' }, { key: 'smtp_ssl', label: 'SMTP SSL', boolean: true }, { key: 'from_email', label: 'From email' }], credentials: [{ key: 'username', label: 'Username' }, { key: 'password', label: 'Password or app password', secret: true }] },
  gmail: { config: [{ key: 'from_email', label: 'Gmail sender address' }, { key: 'token_url', label: 'OAuth token URL (optional)' }], credentials: [{ key: 'access_token', label: 'OAuth access token', secret: true }, { key: 'refresh_token', label: 'OAuth refresh token', secret: true }, { key: 'client_id', label: 'OAuth client ID', secret: true }, { key: 'client_secret', label: 'OAuth client secret', secret: true }, { key: 'email', label: 'Account email' }] },
  outlook: { config: [{ key: 'token_url', label: 'OAuth token URL (optional)' }], credentials: [{ key: 'access_token', label: 'OAuth access token', secret: true }, { key: 'refresh_token', label: 'OAuth refresh token', secret: true }, { key: 'client_id', label: 'OAuth client ID', secret: true }, { key: 'client_secret', label: 'OAuth client secret', secret: true }] },
  twilio: { config: [{ key: 'from_number', label: 'From phone number' }, { key: 'voice_url', label: 'Public voice webhook URL' }, { key: 'allow_recording', label: 'Allow recording when legally permitted', boolean: true }], credentials: [{ key: 'account_sid', label: 'Account SID', secret: true }, { key: 'auth_token', label: 'Auth token', secret: true }] },
  chatwoot: { config: [{ key: 'base_url', label: 'Chatwoot base URL' }, { key: 'account_id', label: 'Account ID' }, { key: 'conversation_id', label: 'Default conversation ID' }], credentials: [{ key: 'access_token', label: 'API access token', secret: true }] },
  evolution_api: { config: [{ key: 'base_url', label: 'Evolution API base URL' }, { key: 'instance', label: 'Instance name' }], credentials: [{ key: 'api_key', label: 'API key', secret: true }] },
  n8n: { config: [{ key: 'webhook_url', label: 'n8n webhook URL' }], credentials: [] },
  twenty_crm: { config: [{ key: 'base_url', label: 'Twenty CRM base URL' }], credentials: [{ key: 'access_token', label: 'API access token', secret: true }] }
}

const emailKeys = ['imap_smtp', 'gmail', 'outlook']

export default function Integrations() {
  const [integrations, setIntegrations] = useState<Integration[]>([])
  const [selected, setSelected] = useState<Integration | null>(null)
  const [config, setConfig] = useState<Record<string, any>>({})
  const [credentials, setCredentials] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [testResult, setTestResult] = useState('')
  const [busy, setBusy] = useState(false)

  const load = async () => {
    try {
      setIntegrations(await api<Integration[]>('/integrations'))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load integrations')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  const open = (integration: Integration) => {
    setSelected(integration)
    setConfig({ ...integration.config })
    setCredentials({})
    setTestResult('')
    setError('')
  }

  const saveAndTest = async () => {
    if (!selected) return
    setBusy(true)
    setError('')
    setTestResult('')
    try {
      const cleanCredentials = Object.fromEntries(Object.entries(credentials).filter(([, value]) => value !== ''))
      await api(`/integrations/${selected.key}`, { method: 'PUT', body: jsonBody({ name: selected.name, provider: selected.provider, config, credentials: cleanCredentials }) })
      const result = await api<{ status: string; detail: string }>(`/integrations/${selected.key}/test`, { method: 'POST' })
      setTestResult(`${result.status}: ${result.detail}`)
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to save integration')
    } finally {
      setBusy(false)
    }
  }

  const test = async (integration: Integration) => {
    setBusy(true)
    setError('')
    try {
      const result = await api<{ status: string; detail: string }>(`/integrations/${integration.key}/test`, { method: 'POST' })
      setTestResult(`${result.status}: ${result.detail}`)
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Connection test failed')
    } finally {
      setBusy(false)
    }
  }

  const sync = async (integration: Integration) => {
    setBusy(true)
    setError('')
    try {
      const result = await api<{ messages: unknown[] }>(`/integrations/${integration.key}/sync`, { method: 'POST' })
      setTestResult(`Synced ${result.messages.length} email message(s)`)
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Email sync failed')
    } finally {
      setBusy(false)
    }
  }

  const disconnect = async (integration: Integration) => {
    await api(`/integrations/${integration.key}`, { method: 'DELETE' })
    await load()
  }

  const tone = (status: string) => status === 'connected' ? 'success' : status === 'failed' ? 'danger' : status === 'pending_verification' || status === 'approval_required' ? 'warning' : 'neutral'
  const fields = selected ? definitions[selected.key] : undefined

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="Integration Marketplace" description="Connect official business APIs securely. Credentials are encrypted and never returned to this interface." />
      <ErrorMessage message={error} />
      {testResult && <GlassCard className="card-padded" style={{ marginBottom: 16 }}><Badge tone={testResult.startsWith('connected') ? 'success' : 'warning'}>{testResult}</Badge></GlassCard>}
      <div className="integration-grid">
        {integrations.map((integration) => <GlassCard className="integration-card" key={integration.key}>
          <div className="card-title"><h3>{integration.name}</h3><Badge tone={tone(integration.status)}>{integration.status.replaceAll('_', ' ')}</Badge></div>
          <p>{integration.description}</p>
          {integration.last_error && <p className="error-message">{integration.last_error}</p>}
          <div className="integration-actions">
            {definitions[integration.key] && integration.availability !== 'unavailable' && <Button variant="secondary" onClick={() => open(integration)}>Configure</Button>}
            {integration.status !== 'disconnected' && integration.status !== 'approval_required' && integration.status !== 'unavailable' && integration.key !== 'website_chat' && <Button variant="ghost" loading={busy} onClick={() => void test(integration)}>Test</Button>}
            {emailKeys.includes(integration.key) && integration.status === 'connected' && <Button variant="secondary" loading={busy} onClick={() => void sync(integration)}>Sync email</Button>}
            {!['disconnected', 'approval_required', 'unavailable'].includes(integration.status) && integration.key !== 'website_chat' && <Button variant="ghost" onClick={() => void disconnect(integration)}>Disconnect</Button>}
          </div>
        </GlassCard>)}
      </div>
      <Modal open={Boolean(selected)} title={`Configure ${selected?.name || 'integration'}`} onClose={() => setSelected(null)}>
        {selected && fields && <div className="stack">
          <p className="muted">{selected.description}</p>
          {fields.config.length > 0 && <h3>Connection settings</h3>}
          {fields.config.map((field) => field.boolean ? <Toggle key={field.key} checked={Boolean(config[field.key])} onChange={(checked) => setConfig({ ...config, [field.key]: checked })} label={field.label} /> : <Field key={field.key} label={field.label}><Input value={config[field.key] || ''} placeholder={field.placeholder} onChange={(event) => setConfig({ ...config, [field.key]: event.target.value })} /></Field>)}
          {fields.credentials.length > 0 && <h3>Encrypted credentials</h3>}
          {fields.credentials.map((field) => <Field key={field.key} label={field.label} hint="Leave blank to keep an existing stored credential."><Input type={field.secret ? 'password' : 'text'} value={credentials[field.key] || ''} placeholder={field.placeholder} onChange={(event) => setCredentials({ ...credentials, [field.key]: event.target.value })} /></Field>)}
          <Button loading={busy} onClick={() => void saveAndTest()}>Save encrypted & test</Button>
        </div>}
      </Modal>
    </motion.div>
  )
}
