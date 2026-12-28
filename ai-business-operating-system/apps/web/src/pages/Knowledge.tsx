import { motion } from 'framer-motion'
import { FileUp, Search, Trash2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { api, jsonBody } from '../api'
import { Badge, Button, EmptyState, ErrorMessage, Field, GlassCard, Input, PageHeader, Textarea } from '../components/ui'
import type { KnowledgeDocument } from '../types'

interface SearchResult {
  id: string
  filename: string
  score: number
  excerpt: string
}

export default function Knowledge() {
  const [documents, setDocuments] = useState<KnowledgeDocument[]>([])
  const [file, setFile] = useState<File | null>(null)
  const [selected, setSelected] = useState<KnowledgeDocument | null>(null)
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<SearchResult[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = async () => {
    try {
      setDocuments(await api<KnowledgeDocument[]>('/knowledge/documents'))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to load knowledge base')
    }
  }

  useEffect(() => {
    void load()
  }, [])

  const upload = async () => {
    if (!file) return
    setBusy(true)
    setError('')
    try {
      const body = new FormData()
      body.append('file', file)
      await api('/knowledge/documents', { method: 'POST', body })
      setFile(null)
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to upload document')
    } finally {
      setBusy(false)
    }
  }

  const openDocument = async (document: KnowledgeDocument) => {
    setSelected(await api<KnowledgeDocument>(`/knowledge/documents/${document.id}`))
  }

  const save = async () => {
    if (!selected) return
    setBusy(true)
    try {
      const updated = await api<KnowledgeDocument>(`/knowledge/documents/${selected.id}`, { method: 'PATCH', body: jsonBody({ filename: selected.filename, text_content: selected.text_content, status: selected.status }) })
      setSelected(updated)
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to save document')
    } finally {
      setBusy(false)
    }
  }

  const remove = async (document: KnowledgeDocument) => {
    if (!window.confirm(`Delete ${document.filename}?`)) return
    try {
      await api(`/knowledge/documents/${document.id}`, { method: 'DELETE' })
      if (selected?.id === document.id) setSelected(null)
      await load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Unable to delete document')
    }
  }

  const search = async () => {
    setResults(await api<SearchResult[]>(`/knowledge/documents/search?query=${encodeURIComponent(query)}`))
  }

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }}>
      <PageHeader title="Knowledge Base" description="Upload policies, catalogues, pricing lists, and business instructions. The AI retrieves only stored, approved context." />
      <ErrorMessage message={error} />
      <div className="grid grid-2">
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Upload business document</h2><Badge tone="info">PDF, text, image</Badge></div>
          <div className="stack"><Field label="File" hint="Maximum 15 MB. Image OCR requires Tesseract in the backend container."><Input type="file" accept=".pdf,.txt,.md,.csv,.json,.png,.jpg,.jpeg,.webp" onChange={(event) => setFile(event.target.files?.[0] || null)} /></Field><Button disabled={!file} loading={busy} onClick={() => void upload()}><FileUp size={16} /> Upload and extract</Button></div>
        </GlassCard>
        <GlassCard className="card-padded">
          <div className="card-title"><h2>Retrieval search</h2><Badge tone="neutral">Grounded context</Badge></div>
          <div className="stack"><Field label="Search approved knowledge"><div style={{ display: 'flex', gap: 8 }}><Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="refund policy" /><Button variant="secondary" onClick={() => void search()}><Search size={16} /></Button></div></Field>{results.map((result) => <div key={result.id} className="kanban-card"><strong>{result.filename}</strong><p>{result.excerpt}</p><Badge>Score {result.score}</Badge></div>)}</div>
        </GlassCard>
      </div>
      <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Documents</h2><Badge>{documents.length}</Badge></div>
        {documents.length === 0 ? <EmptyState title="No documents" description="Upload your first policy, catalogue, or pricing document." /> : <div className="table-wrap"><table><thead><tr><th>Filename</th><th>Type</th><th>Status</th><th>Uploaded</th><th>Actions</th></tr></thead><tbody>{documents.map((document) => <tr key={document.id}><td>{document.filename}</td><td>{document.content_type}</td><td><Badge tone={document.status === 'ready' ? 'success' : document.status === 'failed' ? 'danger' : 'warning'}>{document.status}</Badge>{document.error && <p className="muted">{document.error}</p>}</td><td>{new Date(document.created_at).toLocaleString()}</td><td><div className="row-actions"><Button variant="ghost" onClick={() => void openDocument(document)}>Open</Button><Button variant="ghost" onClick={() => void remove(document)}><Trash2 size={15} /></Button></div></td></tr>)}</tbody></table></div>}
      </GlassCard>
      {selected && <GlassCard className="card-padded" style={{ marginTop: 16 }}>
        <div className="card-title"><h2>Edit {selected.filename}</h2><Button variant="ghost" onClick={() => setSelected(null)}>Close</Button></div>
        <div className="stack"><Field label="Filename"><Input value={selected.filename} onChange={(event) => setSelected({ ...selected, filename: event.target.value })} /></Field><Field label="Approved text content"><Textarea style={{ minHeight: 260 }} value={selected.text_content || ''} onChange={(event) => setSelected({ ...selected, text_content: event.target.value, status: 'ready' })} /></Field><Button loading={busy} onClick={() => void save()}>Save approved content</Button></div>
      </GlassCard>}
    </motion.div>
  )
}
