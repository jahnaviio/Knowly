import { useEffect, useRef, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import * as Dialog from '@radix-ui/react-dialog'
import { AlertTriangle, Menu, MoreHorizontal, Plus, Send, Trash2, X } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { api } from '../lib/api'
import type { ContradictionDetails, Conversation, ConversationSummary, QueryResponse } from '../types'

type ChatMessage = {
  role: 'user' | 'assistant'
  content: string
  citations?: QueryResponse['citations']
  retrieved?: QueryResponse['retrieved_chunks']
  evidenceStatus?: QueryResponse['evidence_status']
  contradiction?: ContradictionDetails | null
}

export function AssistantPage() {
  const location = useLocation()
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [conversation, setConversation] = useState<Conversation | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [question, setQuestion] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [historyOpen, setHistoryOpen] = useState(false)
  const [deleteOpen, setDeleteOpen] = useState(false)
  const [renameOpen, setRenameOpen] = useState(false)
  const [newTitle, setNewTitle] = useState('')
  const [documentCount, setDocumentCount] = useState<number | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const [searchMode, setSearchMode] = useState('hybrid')
  const [topK, setTopK] = useState(5)

  const loadConversations = async () => {
    try {
      const result = await api<{ conversations: ConversationSummary[] }>('/api/conversations')
      setConversations(result.conversations)
      return result.conversations
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Conversation history could not be loaded.')
      return []
    }
  }

  const openConversation = async (id: string) => {
    try {
      const result = await api<Conversation>(`/api/conversations/${id}`)
      setConversation(result)
      setMessages(result.messages.map((message) => {
        let citations: QueryResponse['citations'] = []
        let retrieved: QueryResponse['retrieved_chunks'] = []
        try { citations = JSON.parse(message.citations) as QueryResponse['citations'] } catch { citations = [] }
        try { retrieved = message.retrieved_chunks ? JSON.parse(message.retrieved_chunks) as QueryResponse['retrieved_chunks'] : [] } catch { retrieved = [] }
        let contradiction: ContradictionDetails | null = null
        try { contradiction = message.contradiction ? JSON.parse(message.contradiction) as ContradictionDetails : null } catch { contradiction = null }
        return { role: message.role, content: message.content, citations, retrieved, evidenceStatus: message.evidence_status as QueryResponse['evidence_status'] | undefined, contradiction }
      }))
      setHistoryOpen(false)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The conversation could not be opened.')
    }
  }

  const createConversation = async () => {
    try {
      const result = await api<Conversation>('/api/conversations', { method: 'POST', body: JSON.stringify({ title: 'New conversation' }) })
      await loadConversations()
      setConversation(result)
      setMessages([])
      setError('')
      setHistoryOpen(false)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'A new conversation could not be created.')
    }
  }

  const requestedConversationId = (location.state as { conversationId?: string } | null)?.conversationId

  useEffect(() => {
    api<{ documents: unknown[] }>('/api/documents').then((result) => setDocumentCount(result.documents.length)).catch(() => setDocumentCount(null))
    api<{ preferences: Record<string, string> }>('/api/conversations/preferences/current').then((result) => {
      if (result.preferences.mode) setSearchMode(result.preferences.mode)
      if (result.preferences.topK) setTopK(Number(result.preferences.topK))
    }).catch(() => undefined)
    void api<{ conversations: ConversationSummary[] }>('/api/conversations').then((result) => {
      setConversations(result.conversations)
      if (requestedConversationId) void openConversation(requestedConversationId)
    }).catch((reason: Error) => setError(reason.message))
  }, [requestedConversationId])

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, loading])

  const sendQuestion = async (text?: string) => {
    const content = (text ?? question).trim()
    if (!content || loading) return
    setError('')

    let active = conversation
    if (!active) {
      try {
        active = await api<Conversation>('/api/conversations', { method: 'POST', body: JSON.stringify({ title: 'New conversation' }) })
        setConversation(active)
      } catch (reason) {
        setError(reason instanceof Error ? reason.message : 'A conversation could not be started.')
        return
      }
    }

    setMessages((current) => [...current, { role: 'user', content }])
    setQuestion('')
    setLoading(true)

    try {
      const result = await api<QueryResponse>('/api/query', { method: 'POST', body: JSON.stringify({ question: content, mode: searchMode, top_k: topK, include_evidence: true, conversation_id: active.id }) })
      setMessages((current) => [...current, { role: 'assistant', content: result.answer, citations: result.citations, retrieved: result.retrieved_chunks, evidenceStatus: result.evidence_status, contradiction: result.contradiction ?? null }])
      await loadConversations()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Knowly could not answer this question.')
      setMessages((current) => [...current, { role: 'assistant', content: 'I could not complete this answer. Check the local backend and Ollama connection, then try again.' }])
    } finally {
      setLoading(false)
    }
  }

  const renameConversation = async () => {
    if (!conversation || !newTitle.trim()) return
    try {
      const updated = await api<Conversation>(`/api/conversations/${conversation.id}`, { method: 'PATCH', body: JSON.stringify({ title: newTitle.trim() }) })
      setConversation(updated)
      setRenameOpen(false)
      await loadConversations()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The conversation name could not be changed.')
    }
  }

  const deleteConversation = async () => {
    if (!conversation) return
    try {
      await api(`/api/conversations/${conversation.id}`, { method: 'DELETE' })
      setConversation(null)
      setMessages([])
      setDeleteOpen(false)
      await loadConversations()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The conversation could not be deleted.')
    }
  }

  const suggestions = documentCount && documentCount > 0
    ? ['Summarize the key policies in my documents.', 'What approval requirements are mentioned?', 'How do employees request help or support?', 'Which rules apply to remote work or security?']
    : []

  return (
    <div className="assistant-layout">
      <aside className={`conversation-sidebar ${historyOpen ? 'open' : ''}`}>
        <div className="conversation-head"><button className="icon-button mobile-history-close" onClick={() => setHistoryOpen(false)}><X size={18} /></button><span>Conversations</span><button className="icon-button" onClick={createConversation} title="New conversation"><Plus size={18} /></button></div>
        <button className="button primary new-chat" onClick={createConversation}><Plus size={17} />New chat</button>
        <div className="conversation-list">
          {conversations.length === 0 ? <div className="conversation-empty">No saved conversations yet.</div> : conversations.map((item) => (
            <button key={item.id} className={`conversation-item ${conversation?.id === item.id ? 'active' : ''}`} onClick={() => openConversation(item.id)}>
              <strong>{item.title}</strong><span>{new Date(item.updated_at).toLocaleDateString()}</span>
            </button>
          ))}
        </div>
      </aside>

      {historyOpen && <button className="sidebar-backdrop" onClick={() => setHistoryOpen(false)} aria-label="Close conversation history" />}

      <section className="chat-panel">
        <header className="chat-header"><button className="icon-button history-mobile" onClick={() => setHistoryOpen(true)}><Menu size={18} /></button><div><h1>{conversation?.title ?? 'Ask Knowly'}</h1><p>{documentCount === null ? 'Unable to reach document library' : documentCount === 0 ? 'Upload documents before asking' : 'Answers are based on your document library'}</p></div>{conversation && <div className="chat-header-actions"><button className="icon-button" title="Rename conversation" onClick={() => { setNewTitle(conversation.title); setRenameOpen(true) }}><MoreHorizontal size={18} /></button><button className="icon-button danger" title="Delete conversation" onClick={() => setDeleteOpen(true)}><Trash2 size={16} /></button></div>}</header>

        <div className="chat-scroll">
          {messages.length === 0 ? (
            <div className="chat-empty">
              <div className="chat-empty-mark">K</div>
              <h2>{documentCount === 0 ? 'Upload documents to begin' : 'What would you like to know?'}</h2>
              <p>{documentCount === 0 ? 'Add documents to the library before asking a question.' : 'Ask a question about your uploaded documents.'}</p>
              {documentCount === 0 ? <Link className="button primary" to="/documents">Upload documents</Link> : <div className="suggestions">{suggestions.map((item) => <button key={item} onClick={() => sendQuestion(item)}>{item}</button>)}</div>}
            </div>
          ) : (
            <div className="message-list">
              {messages.map((message, index) => (
                <div className={`message ${message.role}`} key={`${message.role}-${index}`}>
                  {message.role === 'assistant' && <div className="assistant-avatar">K</div>}
                  <div className="message-body">
                    {message.role === 'assistant' && message.evidenceStatus === 'contradictory' && message.contradiction?.detected ? (
                      <div className="contradiction-card" role="alert">
                        <div className="contradiction-head">
                          <AlertTriangle size={16} />
                          <span>Contradictory evidence</span>
                        </div>
                        <p className="contradiction-summary">{message.contradiction.summary}</p>
                        <div className="contradiction-statements">
                          {message.contradiction.statements.map((stmt) => (
                            <div className="contradiction-statement" key={stmt.chunk_id}>
                              <strong>
                                {stmt.source_filename}
                                {stmt.page_number ? ` · Page ${stmt.page_number}` : ''}
                                {stmt.section ? ` · ${stmt.section}` : ''}
                              </strong>
                              <p>{stmt.excerpt}</p>
                            </div>
                          ))}
                        </div>
                        <p className="contradiction-note">Review both sources to confirm which policy applies.</p>
                      </div>
                    ) : message.role === 'assistant' ? (
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
                    ) : (
                      <p>{message.content}</p>
                    )}
                    {message.citations && message.citations.length > 0 && <div className="source-block"><span>Sources</span>{message.citations.map((citation) => <details key={citation.chunk_id}><summary>{citation.source_filename}{citation.page_number ? ` · Page ${citation.page_number}` : ''}</summary><p>{message.retrieved?.find((chunk) => chunk.chunk_id === citation.chunk_id)?.text ?? 'Supporting passage unavailable.'}</p></details>)}</div>}
                  </div>
                </div>
              ))}
              {loading && <div className="message assistant"><div className="assistant-avatar">K</div><div className="typing"><span /><span /><span /></div></div>}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {error && <div className="chat-error">{error}</div>}
        <div className="composer-wrap"><div className="composer"><textarea value={question} onChange={(event) => setQuestion(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); void sendQuestion() } }} placeholder="Ask a question about your documents" rows={1} /><button className="send-button" onClick={() => sendQuestion()} disabled={!question.trim() || loading} aria-label="Send question"><Send size={17} /></button></div><span>Knowly can make mistakes. Verify important answers with the source.</span></div>
      </section>

      <Dialog.Root open={renameOpen} onOpenChange={setRenameOpen}><Dialog.Portal><Dialog.Overlay className="dialog-overlay" /><Dialog.Content className="dialog-content small"><Dialog.Title>Rename conversation</Dialog.Title><input className="dialog-input" value={newTitle} onChange={(event) => setNewTitle(event.target.value)} /><div className="dialog-actions"><Dialog.Close className="button secondary">Cancel</Dialog.Close><button className="button primary" onClick={renameConversation}>Save name</button></div></Dialog.Content></Dialog.Portal></Dialog.Root>
      <Dialog.Root open={deleteOpen} onOpenChange={setDeleteOpen}><Dialog.Portal><Dialog.Overlay className="dialog-overlay" /><Dialog.Content className="dialog-content small"><Dialog.Title>Delete conversation?</Dialog.Title><Dialog.Description>This removes the conversation and its messages from this device.</Dialog.Description><div className="dialog-actions"><Dialog.Close className="button secondary">Cancel</Dialog.Close><button className="button danger-button" onClick={deleteConversation}>Delete</button></div></Dialog.Content></Dialog.Portal></Dialog.Root>
    </div>
  )
}
