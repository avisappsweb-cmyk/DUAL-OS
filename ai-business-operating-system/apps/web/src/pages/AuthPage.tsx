import { motion } from 'framer-motion'
import { useState, type FormEvent } from 'react'
import { useAuth } from '../auth'
import { Button, ErrorMessage, Field, Input } from '../components/ui'

export default function AuthPage() {
  const { login, register } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [name, setName] = useState('')
  const [businessName, setBusinessName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setLoading(true)
    try {
      if (mode === 'login') await login(email, password)
      else await register(name, email, password, businessName)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Authentication failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-shell">
      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />
      <motion.section className="auth-showcase" initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
        <div className="brand-mark large">AI</div>
        <h1>Your business, beautifully in motion.</h1>
        <p>One premium workspace for customers, conversations, voice, CRM, knowledge, and controlled AI automation.</p>
        <div className="auth-points">
          <span>Owner-controlled autonomy</span><span>Encrypted integrations</span><span>Mobile-first Liquid Glass</span>
        </div>
      </motion.section>
      <motion.section className="glass-card auth-card" initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }}>
        <div className="auth-tabs">
          <button className={mode === 'login' ? 'active' : ''} onClick={() => setMode('login')}>Sign in</button>
          <button className={mode === 'register' ? 'active' : ''} onClick={() => setMode('register')}>Create workspace</button>
        </div>
        <h2>{mode === 'login' ? 'Welcome back' : 'Start your AI business OS'}</h2>
        <p className="muted">Secure access with owner permissions and encrypted credentials.</p>
        <form onSubmit={submit} className="form-stack">
          {mode === 'register' && <Field label="Your name"><Input value={name} onChange={(event) => setName(event.target.value)} required /></Field>}
          {mode === 'register' && <Field label="Business name"><Input value={businessName} onChange={(event) => setBusinessName(event.target.value)} required /></Field>}
          <Field label="Email"><Input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></Field>
          <Field label="Password" hint={mode === 'register' ? 'At least 12 characters' : undefined}><Input type="password" minLength={mode === 'register' ? 12 : undefined} value={password} onChange={(event) => setPassword(event.target.value)} required /></Field>
          <ErrorMessage message={error} />
          <Button type="submit" loading={loading}>{mode === 'login' ? 'Sign in securely' : 'Create business workspace'}</Button>
        </form>
      </motion.section>
    </div>
  )
}
