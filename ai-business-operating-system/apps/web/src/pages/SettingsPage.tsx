import { motion } from 'framer-motion'
import { Pencil, Plus, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api'
import { useAuth } from '../auth'
import { Badge, Button, ErrorMessage, Field, GlassCard, Input, Modal, PageHeader, Textarea, Toggle } from '../components/ui'
import type { Business, Product } from '../types'

const emptyProduct = { name: '', description: '', price: '', currency: 'USD', active: true }

export default function SettingsPage() {
  const { business, setBusiness } = useAuth()
  const [name, setName] = useState('')
  const [settings, setSettings] = useState({ instructions: '', policies: '', faqs: '', delivery: '' })
  const [products, setProducts] = useState<Product[]>([])
  const [productOpen, setProductOpen] = useState(false)
  const [editing, setEditing] = useState<Product | null>(null)
  const [product, setProduct] = useState(emptyProduct)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (business) {
      setName(business.name)
      setSettings({ instructions: business.settings.instructions || '', policies: business.settings.policies || '', faqs: business.settings.faqs || '', delivery: business.settings.delivery || '' })
    }
  }, [business])

  useEffect(() => {
    void api<Product[]>('/products').then(setProducts).catch((reason) => setError(reason.message))
  }, [])

  const saveBusiness = async () => {
    setBusy(true)
    setError('')
    try {
      const updated = await api<Business>('/business', { method: 'PATCH', body: jsonBody({ name, settings }) })
      setBusiness(updated)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to save business settings')
    } finally {
      setBusy(false)
    }
  }

  const openProduct = (item?: Product) => {
    setEditing(item || null)
    setProduct(item ? { name: item.name, description: item.description, price: (item.price_cents / 100).toString(), currency: item.currency, active: item.active } : emptyProduct)
    setProductOpen(true)
  }

  const saveProduct = async () => {
    setBusy(true)
    setError('')
    try {
      const payload = { name: product.name, description: product.description, price_cents: Math.round(Number(product.price) * 100), currency: product.currency, active: product.active }
      if (editing) await api(`/products/${editing.id}`, { method: 'PATCH', body: jsonBody(payload) })
      else await api('/products', { method: 'POST', body: jsonBody(payload) })
      setProductOpen(false)
      setProducts(await api<Product[]>('/products'))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to save product')
    } finally {
      setBusy(false)
    }
  }

  const deactivate = async (item: Product) => {
    await api(`/products/${item.id}`, { method: 'DELETE' })
    setProducts(await api<Product[]>('/products'))
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="Business Settings" description="Approved instructions, policies, FAQs, delivery arrangements, and exact product pricing used by the AI." />
      <ErrorMessage message={error} />
      <GlassCard className="card-padded">
        <div className="card-title"><h2>Business knowledge and policies</h2><Badge tone="info">AI context</Badge></div>
        <div className="form-grid">
          <Field label="Business name"><Input value={name} onChange={(event) => setName(event.target.value)} /></Field>
          <Field label="Owner instructions"><Textarea value={settings.instructions} onChange={(event) => setSettings({ ...settings, instructions: event.target.value })} placeholder="How should the AI represent your business?" /></Field>
          <Field label="Policies"><Textarea value={settings.policies} onChange={(event) => setSettings({ ...settings, policies: event.target.value })} placeholder="Refunds, warranties, cancellations, and other approved policies" /></Field>
          <Field label="FAQs"><Textarea value={settings.faqs} onChange={(event) => setSettings({ ...settings, faqs: event.target.value })} placeholder="Approved answers to common questions" /></Field>
          <Field label="Delivery arrangements"><Textarea value={settings.delivery} onChange={(event) => setSettings({ ...settings, delivery: event.target.value })} placeholder="Confirmed delivery times, regions, and limitations" /></Field>
        </div>
        <Button style={{ marginTop: 16 }} loading={busy} onClick={() => void saveBusiness()}>Save business settings</Button>
      </GlassCard>
      <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Products and verified prices</h2><Button onClick={() => openProduct()}><Plus size={16} /> Add product</Button></div>
        <div className="table-wrap"><table><thead><tr><th>Product</th><th>Price</th><th>Status</th><th>Actions</th></tr></thead><tbody>{products.map((item) => <tr key={item.id}><td><strong>{item.name}</strong><p className="muted">{item.description}</p></td><td>{(item.price_cents / 100).toFixed(2)} {item.currency}</td><td><Badge tone={item.active ? 'success' : 'neutral'}>{item.active ? 'Active' : 'Inactive'}</Badge></td><td><div className="row-actions"><Button variant="ghost" onClick={() => openProduct(item)}><Pencil size={15} /></Button><Button variant="ghost" onClick={() => void deactivate(item)}><Trash2 size={15} /></Button></div></td></tr>)}</tbody></table></div>
      </GlassCard>
      <Modal open={productOpen} title={editing ? 'Edit product' : 'Add product'} onClose={() => setProductOpen(false)}>
        <div className="form-grid"><Field label="Name"><Input value={product.name} onChange={(event) => setProduct({ ...product, name: event.target.value })} /></Field><Field label="Price"><Input type="number" min="0" step="0.01" value={product.price} onChange={(event) => setProduct({ ...product, price: event.target.value })} /></Field><Field label="Description"><Textarea value={product.description} onChange={(event) => setProduct({ ...product, description: event.target.value })} /></Field><Field label="Currency"><Input value={product.currency} onChange={(event) => setProduct({ ...product, currency: event.target.value.toUpperCase() })} /></Field><div className="full"><Toggle checked={product.active} onChange={(active) => setProduct({ ...product, active })} label="Active for quotations and AI context" /></div><div className="full"><Button disabled={!product.name || product.price === ''} loading={busy} onClick={() => void saveProduct()}>Save product</Button></div></div>
      </Modal>
    </motion.div>
  )
}
