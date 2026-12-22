import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { BarChart3, Download } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api } from '../lib/api'
import type { EvaluationRun } from '../types'

export function InsightsPage() {
  const navigate = useNavigate()
  const [runs, setRuns] = useState<EvaluationRun[]>([])
  const [error, setError] = useState('')
  const [strategy, setStrategy] = useState('All')

  useEffect(() => {
    api<{ runs: EvaluationRun[] }>('/api/evaluation/runs').then((result) => setRuns(result.runs)).catch((reason: Error) => setError(reason.message))
  }, [])

  const filtered = useMemo(() => strategy === 'All' ? runs : runs.filter((run) => run.retrieval_strategy === strategy), [runs, strategy])
  const chartData = filtered.map((run, index) => ({
    name: `${run.retrieval_strategy} (k=${run.top_k} #${index + 1})`,
    recall: Number(run.metrics['recall@5'] ?? 0),
    ranking: Number(run.metrics.mrr ?? 0),
    p50: Number(run.latency?.end_to_end?.p50_ms ?? 0),
    p95: Number(run.latency?.end_to_end?.p95_ms ?? 0),
  }))
  const best = filtered.length ? [...filtered].sort((a, b) => Number(b.metrics['recall@5'] ?? 0) - Number(a.metrics['recall@5'] ?? 0))[0] : null

  const exportData = (format: 'csv' | 'json') => {
    if (!filtered.length) return
    const content = format === 'json' ? JSON.stringify(filtered, null, 2) : toCsv(filtered)
    const blob = new Blob([content], { type: format === 'json' ? 'application/json' : 'text/csv' })
    const link = document.createElement('a')
    link.href = URL.createObjectURL(blob)
    link.download = `knowly-evaluation.${format}`
    link.click()
    URL.revokeObjectURL(link.href)
  }

  return (
    <div className="page-stack">
      <div className="page-header"><div><div className="eyebrow">Measured results</div><h1>Performance Insights</h1><p>Compare completed evaluation runs without presenting estimates as benchmark facts.</p></div>{filtered.length > 0 && <div className="header-actions"><button className="button secondary" onClick={() => exportData('csv')}><Download size={16} />CSV</button><button className="button secondary" onClick={() => exportData('json')}><Download size={16} />JSON</button></div>}</div>
      {error && <div className="notice error"><strong>Results unavailable</strong><span>{error}</span></div>}
      {runs.length === 0 ? <section className="panel empty-insights"><div className="empty-icon"><BarChart3 size={22} /></div><h2>No evaluation results yet</h2><p>Run an evaluation to see real retrieval quality, answer estimates and response time.</p><button className="button primary" onClick={() => navigate('/evaluation')}>Run evaluation</button></section> : (
        <>
          <section className="insights-toolbar"><label>Search method<select value={strategy} onChange={(event) => setStrategy(event.target.value)}><option>All</option>{[...new Set(runs.map((run) => run.retrieval_strategy))].map((item) => <option key={item}>{item}</option>)}</select></label>{best && <div className="best-result"><span>Highest source recall in this view</span><strong>{best.retrieval_strategy}</strong></div>}</section>
          {filtered.length > 0 && <section className="insights-grid">
            <div className="panel chart-panel"><div className="panel-head"><div><span className="eyebrow">Retrieval</span><h2>Source recall and ranking</h2></div></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><BarChart data={chartData}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" /><YAxis domain={[0, 1]} /><Tooltip /><Bar dataKey="recall" name="Source recall" fill="#2F6BFF" radius={[5,5,0,0]} /><Bar dataKey="ranking" name="MRR" fill="#82C7B7" radius={[5,5,0,0]} /></BarChart></ResponsiveContainer></div></div>
            <div className="panel chart-panel"><div className="panel-head"><div><span className="eyebrow">Performance</span><h2>Response time</h2></div></div><div className="chart-wrap"><ResponsiveContainer width="100%" height="100%"><LineChart data={chartData}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" /><YAxis /><Tooltip /><Line type="monotone" dataKey="p50" name="P50 ms" stroke="#173F5F" strokeWidth={2} /><Line type="monotone" dataKey="p95" name="P95 ms" stroke="#82C7B7" strokeWidth={2} /></LineChart></ResponsiveContainer></div></div>
          </section>}
          {filtered.length > 1 && <section className="panel explanation-panel"><h2>What the results say</h2><p>{buildComparison(filtered)}</p></section>}
          <section className="panel"><div className="panel-head"><div><span className="eyebrow">History</span><h2>Evaluation runs</h2></div></div><div className="history-table"><div className="history-head"><span>Run</span><span>Method</span><span>Top K</span><span>Recall@5</span><span>P95</span></div>{filtered.map((run) => <div className="history-row" key={run.run_id}><span>{new Date(run.date).toLocaleDateString()}</span><strong>{run.retrieval_strategy}</strong><span>{run.top_k}</span><span>{Number(run.metrics['recall@5'] ?? 0).toFixed(3)}</span><span>{Number(run.latency?.end_to_end?.p95_ms ?? 0).toFixed(0)} ms</span></div>)}</div></section>
        </>
      )}
    </div>
  )
}

function toCsv(runs: EvaluationRun[]) {
  const keys = [
    'run_id',
    'date',
    'retrieval_strategy',
    'top_k',
    'status',
    'recall@5',
    'mrr',
    'ndcg@5',
    'citation_correct',
    'unanswerable_behavior_correct',
    'p50_ms',
    'p95_ms',
    'mean_ms',
  ]
  const rows = runs.map((run) => [
    run.run_id,
    run.date,
    run.retrieval_strategy,
    run.top_k,
    run.status,
    run.metrics['recall@5'] ?? '',
    run.metrics.mrr ?? '',
    run.metrics['ndcg@5'] ?? '',
    run.metrics.citation_correct ?? '',
    run.metrics.unanswerable_behavior_correct ?? '',
    run.latency?.end_to_end?.p50_ms ?? '',
    run.latency?.end_to_end?.p95_ms ?? '',
    run.latency?.end_to_end?.mean_ms ?? '',
  ].map((value) => `"${String(value).replaceAll('"', '""')}"`).join(','))
  return [keys.join(','), ...rows].join('\n')
}

function buildComparison(runs: EvaluationRun[]) {
  const ranked = [...runs].sort((a, b) => Number(b.metrics['recall@5'] ?? 0) - Number(a.metrics['recall@5'] ?? 0))
  const best = ranked[0]
  const slowest = [...runs].sort((a, b) => Number(b.latency?.end_to_end?.p95_ms ?? 0) - Number(a.latency?.end_to_end?.p95_ms ?? 0))[0]
  return `${best.retrieval_strategy} has the highest source recall in this view. ${slowest.retrieval_strategy} has the highest P95 response time among the displayed runs. These observations use only saved run data.`
}
