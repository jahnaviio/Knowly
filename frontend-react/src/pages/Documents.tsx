import { useEffect, useMemo, useRef, useState } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import { Download, Eye, FileText, RefreshCw, Search, Trash2, Upload, X } from 'lucide-react'
import { api, apiBase } from '../lib/api'
import type { DocumentRecord } from '../types'

const categories = ['All', 'HR', 'Finance', 'Operations', 'IT', 'Technical', 'General']

export function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('All')
  const [sort, setSort] = useState<'date' | 'name'>('date')
  const [uploadCategory, setUploadCategory] = useState('General')
  const [uploading, setUploading] = useState(false)
  const [selected, setSelected] = useState<DocumentRecord | null>(null)
  const [deleteTarget, setDeleteTarget] = useState<DocumentRecord | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)

  const load = () => {
    setLoading(true)
    api<{ documents: DocumentRecord[] }>('/api/documents')
      .then((result) => setDocuments(result.documents))
      .catch((reason: Error) => setError(reason.message))
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    api<{ documents: DocumentRecord[] }>('/api/documents')
      .then((result) => setDocuments(result.documents))
      .catch((reason: Error) => setError(reason.message))
      .finally(() => setLoading(false))
  }, [])

  const uploadFiles = async (files: FileList | null) => {
    if (!files?.length) return
    setUploading(true)
    setError('')
    setNotice('')
    let added = 0
    let duplicates = 0
    const failures: string[] = []
    for (const file of Array.from(files)) {
      const form = new FormData()
      form.append('file', file)
      form.append('category', uploadCategory)
      try {
        const result = await api<{ document: DocumentRecord; duplicate: boolean }>('/api/documents/upload', { method: 'POST', body: form })
        if (result.duplicate) duplicates += 1
        else added += 1
      } catch (reason) {
        const message = reason instanceof Error ? reason.message : 'Upload failed.'
        failures.push(`${file.name}: ${message}`)
      }
    }
    const parts: string[] = []
    if (added) parts.push(`${added} document${added === 1 ? '' : 's'} ready to search`)
    if (duplicates) parts.push(`${duplicates} duplicate${duplicates === 1 ? '' : 's'} skipped`)
    if (parts.length) setNotice(parts.join(' · ') + '.')
    if (failures.length) setError(failures.join(' | '))
    setUploading(false)
    load()
  }

  const changeCategory = async (documentId: string, nextCategory: string) => {
    try {
      await api(`/api/documents/${documentId}/category`, { method: 'PATCH', body: JSON.stringify({ category: nextCategory }) })
      setNotice('Document category updated.')
      load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The category could not be updated.')
    }
  }

  const loadDemo = async () => {
    setUploading(true)
    setError('')
    try {
      const result = await api<{ loaded: number; duplicates: number }>('/api/documents/load-demo', { method: 'POST' })
      setNotice(`${result.loaded} demo document${result.loaded === 1 ? '' : 's'} added${result.duplicates ? ` · ${result.duplicates} duplicate${result.duplicates === 1 ? '' : 's'} found` : ''}.`)
      load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Demo documents could not be loaded.')
    } finally {
      setUploading(false)
    }
  }

  const removeDocument = async () => {
    if (!deleteTarget) return
    try {
      await api(`/api/documents/${deleteTarget.document_id}`, { method: 'DELETE' })
      setNotice(`${deleteTarget.source_filename} was deleted from Knowly.`)
      setDeleteTarget(null)
      load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The document could not be deleted.')
    }
  }

  const retryDocument = async (document: DocumentRecord) => {
    try {
      await api(`/api/documents/${document.document_id}/reindex`, { method: 'POST' })
      setNotice(`Re-processing ${document.source_filename}.`)
      load()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The document could not be re-indexed.')
    }
  }

  const visible = useMemo(() => {
    const filtered = documents.filter((document) => {
      const matchesSearch = document.source_filename.toLowerCase().includes(search.toLowerCase())
      const matchesCategory = category === 'All' || (document.category ?? 'General') === category
      return matchesSearch && matchesCategory
    })
    return [...filtered].sort((a, b) => sort === 'name'
      ? a.source_filename.localeCompare(b.source_filename)
      : b.ingestion_timestamp.localeCompare(a.ingestion_timestamp))
  }, [documents, search, category, sort])

  return (
    <div className="page-stack">
      <div className="page-header"><div><div className="eyebrow">Knowledge base</div><h1>Document Library</h1><p>Manage the files Knowly can use to answer questions.</p></div><button className="button secondary" onClick={loadDemo} disabled={uploading}><FileText size={17} />Load demo documents</button></div>
      {error && <div className="notice error"><strong>Action needed</strong><span>{error}</span></div>}
      {notice && <div className="notice success"><strong>Updated</strong><span>{notice}</span></div>}

      <section className="upload-zone" onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); void uploadFiles(event.dataTransfer.files) }} onClick={() => inputRef.current?.click()}>
        <input ref={inputRef} type="file" accept=".pdf,.txt,.docx" multiple hidden onChange={(event) => void uploadFiles(event.target.files)} />
        <div className="upload-icon"><Upload size={21} /></div>
        <div><strong>{uploading ? 'Processing uploaded files' : 'Drop documents here or choose files'}</strong><p>PDF, TXT, or DOCX · up to 25 MB per file</p></div>
        <select value={uploadCategory} onClick={(event) => event.stopPropagation()} onChange={(event) => setUploadCategory(event.target.value)} aria-label="Upload category">
          {categories.slice(1).map((item) => <option key={item}>{item}</option>)}
        </select>
      </section>

      <section className="library-panel">
        <div className="library-toolbar">
          <label className="search-field"><Search size={16} /><input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search documents" /></label>
          <select value={category} onChange={(event) => setCategory(event.target.value)} aria-label="Filter by category"><option>All</option>{categories.slice(1).map((item) => <option key={item}>{item}</option>)}</select>
          <select value={sort} onChange={(event) => setSort(event.target.value as 'date' | 'name')} aria-label="Sort documents"><option value="date">Newest first</option><option value="name">Name</option></select>
        </div>
        {loading ? <div className="table-skeleton" /> : visible.length === 0 ? <div className="empty-state"><div className="empty-icon"><FileText size={22} /></div><h2>No documents found</h2><p>Upload documents or try another search or filter.</p></div> : (
          <div className="document-table">
            <div className="document-table-head"><span>Name</span><span>Category</span><span>Status</span><span>Uploaded</span><span /></div>
            {visible.map((document) => (
              <div className="document-row" key={document.document_id}>
                <button className="document-name" onClick={() => setSelected(document)}><div className="file-avatar"><FileText size={18} /></div><div><strong>{document.source_filename}</strong><span>{document.original_extension.toUpperCase().replace('.', '')}{document.page_count ? ` · ${document.page_count} pages` : ''}{document.file_size ? ` · ${formatBytes(document.file_size)}` : ''}</span></div></button>
                <select value={document.category ?? 'General'} onChange={(event) => void changeCategory(document.document_id, event.target.value)} aria-label={`Category for ${document.source_filename}`}>
                  {categories.slice(1).map((item) => <option key={item}>{item}</option>)}
                </select>
                <span className={`status-badge ${document.ingestion_status}`}>{document.ingestion_status === 'indexed' ? 'Ready' : document.ingestion_status === 'failed' ? 'Failed' : 'Processing'}</span>
                <span>{new Date(document.ingestion_timestamp).toLocaleDateString()}</span>
                <div className="row-actions">
                  {document.ingestion_status === 'failed' && <button className="icon-button" onClick={() => retryDocument(document)} title="Retry processing"><RefreshCw size={16} /></button>}
                  <button className="icon-button" onClick={() => setSelected(document)} title="View document"><Eye size={16} /></button>
                  <button className="icon-button danger" onClick={() => setDeleteTarget(document)} title="Delete document"><Trash2 size={16} /></button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <Dialog.Root open={!!selected} onOpenChange={(open) => !open && setSelected(null)}><Dialog.Portal><Dialog.Overlay className="dialog-overlay" /><Dialog.Content className="dialog-content">
        {selected && <><div className="dialog-head"><div><span className="eyebrow">Document preview</span><Dialog.Title>{selected.source_filename}</Dialog.Title></div><Dialog.Close className="icon-button"><X size={18} /></Dialog.Close></div>{selected.ingestion_status === 'failed' ? <div className="notice error"><strong>Processing failed</strong><span>{selected.error ?? 'No readable text could be extracted.'}</span></div> : <><div className="preview-body">{selected.chunks?.length ? selected.chunks.slice(0, 8).map((chunk) => <p key={chunk.chunk_id}>{chunk.text}</p>) : <p>No text preview is available.</p>}</div><a className="button secondary" href={`${apiBase}/api/documents/${selected.document_id}/download`} target="_blank" rel="noreferrer"><Download size={16} />Download original</a></>}</>}
      </Dialog.Content></Dialog.Portal></Dialog.Root>

      <Dialog.Root open={!!deleteTarget} onOpenChange={(open) => !open && setDeleteTarget(null)}><Dialog.Portal><Dialog.Overlay className="dialog-overlay" /><Dialog.Content className="dialog-content small"><Dialog.Title>Delete document?</Dialog.Title><Dialog.Description>{deleteTarget?.source_filename} will be removed from the document library and search index.</Dialog.Description><div className="dialog-actions"><Dialog.Close className="button secondary">Cancel</Dialog.Close><button className="button danger-button" onClick={removeDocument}>Delete document</button></div></Dialog.Content></Dialog.Portal></Dialog.Root>
    </div>
  )
}

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
