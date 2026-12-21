import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, FileText, FolderOpen, MessageSquareText, Upload } from 'lucide-react'
import { motion } from 'motion/react'
import { api } from '../lib/api'
import type { ConversationSummary, DocumentRecord } from '../types'

export function HomePage() {
  const navigate = useNavigate()
  const [documents, setDocuments] = useState<DocumentRecord[]>([])
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([
      api<{ documents: DocumentRecord[] }>('/api/documents'),
      api<{ conversations: ConversationSummary[] }>('/api/conversations'),
    ]).then(([docs, chats]) => {
      setDocuments(docs.documents.filter((item) => item.ingestion_status !== 'deleted'))
      setConversations(chats.conversations)
    }).catch((reason: Error) => setError(reason.message)).finally(() => setLoading(false))
  }, [])

  const ready = documents.filter((item) => item.ingestion_status === 'indexed')

  return (
    <div className="page-stack">
      <motion.section className="welcome-panel" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}>
        <div>
          <div className="eyebrow">Your knowledge workspace</div>
          <h1>Welcome to Knowly</h1>
          <p>Find answers across your organization’s documents.</p>
        </div>
        <div className="welcome-actions">
          <button className="button primary" onClick={() => navigate('/ask')}><MessageSquareText size={17} />Ask Knowly</button>
          <button className="button secondary" onClick={() => navigate('/documents')}><Upload size={17} />Upload documents</button>
        </div>
      </motion.section>

      {error && <div className="notice error"><strong>Knowly could not reach the local backend.</strong><span>{error}</span></div>}

      {loading ? (
        <div className="metric-grid"><div className="metric-card skeleton" /><div className="metric-card skeleton" /><div className="metric-card skeleton" /></div>
      ) : (
        <section className="metric-grid">
          <div className="metric-card"><div className="metric-icon"><FolderOpen size={19} /></div><div><span>Total documents</span><strong>{documents.length}</strong></div></div>
          <div className="metric-card"><div className="metric-icon teal"><FileText size={19} /></div><div><span>Ready to search</span><strong>{ready.length}</strong></div></div>
          <div className="metric-card"><div className="metric-icon amber"><MessageSquareText size={19} /></div><div><span>Recent conversations</span><strong>{conversations.length}</strong></div></div>
        </section>
      )}

      {ready.length === 0 && !loading && (
        <motion.section className="onboarding" initial={{ opacity: 0 }} animate={{ opacity: 1 }}>
          <div className="onboarding-icon"><Upload size={22} /></div>
          <div className="onboarding-copy"><h2>Start with a document</h2><p>Upload a policy, handbook or procedure. Knowly will organize the content so you can ask questions about it.</p></div>
          <button className="button primary" onClick={() => navigate('/documents')}>Upload documents</button>
        </motion.section>
      )}

      <section className="dashboard-grid">
        <div className="panel">
          <div className="panel-head"><div><span className="eyebrow">Library</span><h2>Recent documents</h2></div><button className="text-button" onClick={() => navigate('/documents')}>View all <ArrowRight size={15} /></button></div>
          {documents.length === 0 ? <div className="empty-inline">No documents uploaded yet.</div> : (
            <div className="recent-list">
              {[...documents].sort((a, b) => b.ingestion_timestamp.localeCompare(a.ingestion_timestamp)).slice(0, 5).map((document) => (
                <button className="recent-row" key={document.document_id} onClick={() => navigate('/documents')}>
                  <div className="file-avatar"><FileText size={18} /></div>
                  <div className="recent-main"><strong>{document.source_filename}</strong><span>{document.category ?? 'General'} · {document.ingestion_status === 'indexed' ? 'Ready' : document.ingestion_status === 'failed' ? 'Failed' : 'Processing'}</span></div>
                  <span className={`status-dot ${document.ingestion_status}`} />
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="panel">
          <div className="panel-head"><div><span className="eyebrow">Conversations</span><h2>Recent activity</h2></div><button className="text-button" onClick={() => navigate('/ask')}>Open assistant <ArrowRight size={15} /></button></div>
          {conversations.length === 0 ? <div className="empty-inline">Your conversations will appear here.</div> : (
            <div className="recent-list">
              {conversations.slice(0, 5).map((conversation) => (
                <button className="recent-row" key={conversation.id} onClick={() => navigate('/ask', { state: { conversationId: conversation.id } })}>
                  <div className="file-avatar conversation"><MessageSquareText size={18} /></div>
                  <div className="recent-main"><strong>{conversation.title}</strong><span>{new Date(conversation.updated_at).toLocaleString()}</span></div>
                </button>
              ))}
            </div>
          )}
        </div>
      </section>
    </div>
  )
}
