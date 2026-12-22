import { useEffect, useState } from 'react'
import { ChevronDown, Save } from 'lucide-react'
import * as Switch from '@radix-ui/react-switch'
import { api } from '../lib/api'

export function SettingsPage() {
  const [theme, setTheme] = useState<'light' | 'dark'>((localStorage.getItem('knowly-theme') as 'dark' | null) ?? 'light')
  const [mode, setMode] = useState('hybrid')
  const [topK, setTopK] = useState(5)
  const [reranker, setReranker] = useState(false)
  const [chunkSize, setChunkSize] = useState(512)
  const [chunkOverlap, setChunkOverlap] = useState(64)
  const [advanced, setAdvanced] = useState(false)
  const [config, setConfig] = useState<Record<string, unknown>>({})
  const [status, setStatus] = useState<Record<string, any>>({})
  const [ollamaStatus, setOllamaStatus] = useState<{ provider?: string; configured?: boolean; reachable: boolean; model_available: boolean; model: string } | null>(null)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([
      api<Record<string, unknown>>('/api/config'),
      api<Record<string, any>>('/api/system/status'),
      api<{ preferences: Record<string, string> }>('/api/conversations/preferences/current'),
    ]).then(([configResult, statusResult, preferences]) => {
      setConfig(configResult)
      setStatus(statusResult)
      const values = preferences.preferences
      if (values.mode) setMode(values.mode)
      if (values.topK) setTopK(Number(values.topK))
      if (values.reranker) setReranker(values.reranker === 'true')
      if (values.chunkSize) setChunkSize(Number(values.chunkSize))
      if (values.chunkOverlap) setChunkOverlap(Number(values.chunkOverlap))
    }).catch((reason: Error) => setError(reason.message))
    api<{ provider?: string; configured?: boolean; reachable: boolean; model_available: boolean; model: string }>('/api/llm/health')
      .then((res) => setOllamaStatus(res))
      .catch(() => setOllamaStatus(null))
  }, [])

  const applyTheme = (next: 'light' | 'dark') => {
    setTheme(next)
    localStorage.setItem('knowly-theme', next)
    document.documentElement.dataset.theme = next
  }

  const savePreferences = async () => {
    setNotice('')
    setError('')
    try {
      await api('/api/conversations/preferences/current', { method: 'PUT', body: JSON.stringify({ preferences: { mode, topK, reranker, chunkSize, chunkOverlap, theme } }) })
      localStorage.setItem('knowly-theme', theme)
      document.documentElement.dataset.theme = theme
      setNotice('Your preference changes were saved on this device.')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Preferences could not be saved.')
    }
  }

  return (
    <div className="page-stack">
      <div className="page-header"><div><div className="eyebrow">Preferences</div><h1>Settings</h1><p>Choose how Knowly looks and how it searches documents.</p></div><button className="button primary" onClick={savePreferences}><Save size={16} />Save changes</button></div>
      {error && <div className="notice error"><strong>Could not load settings</strong><span>{error}</span></div>}
      {notice && <div className="notice success"><strong>Saved</strong><span>{notice}</span></div>}

      <section className="settings-grid">
        <div className="settings-main">
          <section className="panel settings-section"><div className="panel-head"><div><span className="eyebrow">General</span><h2>Appearance</h2></div></div><div className="setting-row"><div><strong>Theme</strong><p>Choose a light or dark workspace.</p></div><select value={theme} onChange={(event) => applyTheme(event.target.value as 'light' | 'dark')}><option value="light">Light</option><option value="dark">Dark</option></select></div></section>

          <section className="panel settings-section"><div className="panel-head"><div><span className="eyebrow">AI configuration</span><h2>Local models</h2></div></div><div className="setting-row"><div><strong>Answer model</strong><p>{String(config.llm_model ?? 'llama3.2:3b')}</p></div><span className={`status-badge ${status.status === 'ok' ? 'indexed' : 'failed'}`}>{status.status === 'ok' ? 'Backend connected' : 'Unavailable'}</span></div><div className="setting-row"><div><strong>Document embedding model</strong><p>{String(config.embedding_model ?? 'Sentence Transformers MiniLM')}</p></div></div><div className="setting-row"><div><strong>LLM connection ({String(config.llm_provider ?? ollamaStatus?.provider ?? 'ollama')})</strong><p>Configured provider for evidence-grounded answers.</p></div><span className={`status-badge ${ollamaStatus?.reachable && ollamaStatus.model_available ? 'indexed' : 'failed'}`}>{ollamaStatus === null ? 'Checking…' : ollamaStatus.provider === 'gemini' ? (ollamaStatus.configured ? `Configured · ${ollamaStatus.model}` : 'API key missing') : !ollamaStatus.reachable ? 'Not running' : ollamaStatus.model_available ? `Connected · ${ollamaStatus.model}` : 'Model not installed'}</span></div></section>

          <section className="panel settings-section"><div className="panel-head"><div><span className="eyebrow">Search</span><h2>Answer settings</h2></div></div><div className="setting-row"><div><strong>Default search method</strong><p>Combined search is a balanced local default.</p></div><select value={mode} onChange={(event) => setMode(event.target.value)}><option value="semantic">Meaning-based</option><option value="keyword">Keyword</option><option value="hybrid">Combined search</option><option value="reranked">Combined search with refinement</option></select></div><div className="setting-row"><div><strong>Number of search results</strong><p>More passages can improve coverage but may increase response time.</p></div><select value={topK} onChange={(event) => setTopK(Number(event.target.value))}>{[3,5,8,10,15].map((value) => <option key={value} value={value}>{value}</option>)}</select></div><div className="setting-row"><div><strong>Optional result refinement</strong><p>Requires enabling reranker in configs/settings.yaml and restarting the backend. Currently {config.reranker_enabled ? 'enabled' : 'disabled'}.</p></div><Switch.Root className="switch" checked={reranker} onCheckedChange={setReranker}><Switch.Thumb className="switch-thumb" /></Switch.Root></div></section>

          <button className="advanced-toggle" onClick={() => setAdvanced((value) => !value)}><span>Advanced indexing settings</span><ChevronDown size={16} className={advanced ? 'rotate-180' : ''} /></button>
          {advanced && <section className="panel settings-section"><div className="notice warning"><strong>Changing passage size or overlap may require re-indexing documents.</strong><span>The current stored index is not changed automatically when these preference values are saved.</span></div><div className="setting-row"><div><strong>Passage size</strong><p>Characters grouped into each searchable passage.</p></div><input className="number-input" type="number" min={100} max={2000} value={chunkSize} onChange={(event) => setChunkSize(Number(event.target.value))} /></div><div className="setting-row"><div><strong>Passage overlap</strong><p>How much neighboring passages repeat to preserve context.</p></div><input className="number-input" type="number" min={0} max={500} value={chunkOverlap} onChange={(event) => setChunkOverlap(Number(event.target.value))} /></div></section>}
        </div>

        <aside className="settings-aside"><section className="panel system-panel"><span className="eyebrow">System information</span><dl><div><dt>Backend</dt><dd>{status.status === 'ok' ? 'Connected' : 'Unavailable'}</dd></div><div><dt>Memory available</dt><dd>{status.memory?.available_gb ? `${status.memory.available_gb} GB` : 'Unavailable'}</dd></div><div><dt>CPU usage</dt><dd>{status.cpu_percent != null ? `${status.cpu_percent}%` : 'Unavailable'}</dd></div><div><dt>Storage</dt><dd>Local device</dd></div></dl></section><section className="panel system-panel"><span className="eyebrow">About Knowly</span><p>Knowly is a local-first knowledge workspace. It does not require a paid API.</p><p>Authentication and production tenant isolation are not implemented in this local application.</p></section></aside>
      </section>
    </div>
  )
}
