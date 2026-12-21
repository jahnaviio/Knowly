import { useEffect, useState } from 'react'
import { ChevronDown, Play } from 'lucide-react'
import { api } from '../lib/api'
import type { EvaluationRun } from '../types'

export function EvaluationPage() {
  const [runs, setRuns] = useState<EvaluationRun[]>([])
  const [selected, setSelected] = useState<EvaluationRun | null>(null)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')
  const [mode, setMode] = useState('hybrid')
  const [topK, setTopK] = useState(5)
  const [advanced, setAdvanced] = useState(false)
  const [datasetInfo, setDatasetInfo] = useState<{ question_count: number; document_count: number } | null>(null)
  const [rerankerEnabled, setRerankerEnabled] = useState(false)

  const load = () => {
    api<{ runs: EvaluationRun[] }>('/api/evaluation/runs').then((result) => {
      setRuns(result.runs)
      setSelected(result.runs[0] ?? null)
    }).catch((reason: Error) => setError(reason.message))
    api<{ question_count: number; document_count: number }>('/api/evaluation/datasets/demo')
      .then((info) => setDatasetInfo(info))
      .catch(() => setDatasetInfo(null))
    api<{ reranker_enabled?: boolean }>('/api/config')
      .then((cfg) => setRerankerEnabled(Boolean(cfg.reranker_enabled)))
      .catch(() => setRerankerEnabled(false))
  }

  useEffect(load, [])

  const runEvaluation = async () => {
    setRunning(true)
    setError('')
    try {
      const result = await api<EvaluationRun>('/api/evaluation/run', { method: 'POST', body: JSON.stringify({ dataset_path: 'demo_dataset.json', retrieval_mode: mode, top_k: topK }) })
      setSelected(result)
      setRuns((current) => [result, ...current])
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Evaluation could not be completed.')
    } finally {
      setRunning(false)
    }
  }

  const metrics = selected?.metrics ?? null

  return (
    <div className="page-stack">
      <div className="page-header"><div><div className="eyebrow">Quality workspace</div><h1>Evaluation Lab</h1><p>Run Knowly against a set of questions and inspect measured results.</p></div></div>

      {error && <div className="notice error"><strong>Evaluation could not run</strong><span>{error}</span></div>}

      <section className="evaluation-layout">
        <div className="panel setup-panel">
          <div className="panel-head"><div><span className="eyebrow">Dataset</span><h2>Demo evaluation set</h2></div><span className="status-badge indexed">Demo data</span></div>
          <p className="muted">A small, fictional dataset for learning and testing. It is not a human-validated ground-truth benchmark.</p>
          <div className="dataset-stats"><div><strong>{datasetInfo?.question_count ?? '—'}</strong><span>questions</span></div><div><strong>{datasetInfo?.document_count ?? '—'}</strong><span>sample documents</span></div></div>
          <button className="advanced-toggle" onClick={() => setAdvanced((value) => !value)} aria-expanded={advanced}><span>Advanced options</span><ChevronDown size={16} className={advanced ? 'rotate-180' : ''} /></button>
          {advanced && <div className="advanced-grid"><label>Search method<select value={mode} onChange={(event) => setMode(event.target.value)}><option value="semantic">Meaning-based search</option><option value="keyword">Keyword search</option><option value="hybrid">Combined search</option><option value="reranked">Combined search with refinement{rerankerEnabled ? '' : ' (reranker disabled)'}</option></select></label><label>Number of results<select value={topK} onChange={(event) => setTopK(Number(event.target.value))}>{[3,5,10,15].map((value) => <option value={value} key={value}>{value} passages</option>)}</select></label></div>}
          <button className="button primary run-button" onClick={runEvaluation} disabled={running}><Play size={16} />{running ? 'Running evaluation...' : 'Run evaluation'}</button>
          {running && <div className="progress-line"><span /></div>}
        </div>

        <div className="panel results-panel">
          <div className="panel-head"><div><span className="eyebrow">Latest result</span><h2>{selected ? `${selected.retrieval_strategy} evaluation` : 'No evaluation run yet'}</h2></div>{selected && <span className="status-badge indexed">Completed</span>}</div>
          {!selected ? <div className="empty-state"><h2>Run the first evaluation</h2><p>The demo dataset will produce a real run and save it to this device.</p></div> : metrics && (
            <>
              <div className="metric-grid evaluation-metrics">
                {[
                  [selected.metrics[`recall@${selected.top_k}`] !== undefined ? `recall@${selected.top_k}` : 'recall@5', `Source recall@${selected.top_k}`, 'How often relevant sources appeared in the top results (answerable only).'],
                  ['mrr', 'Result ranking (MRR)', 'How highly the first relevant source was ranked.'],
                  [selected.metrics[`ndcg@${selected.top_k}`] !== undefined ? `ndcg@${selected.top_k}` : 'ndcg@5', `Ranking quality (NDCG@${selected.top_k})`, 'Document-deduplicated ranking quality bounded between 0 and 1.'],
                  [selected.metrics.unanswerable_accuracy !== undefined ? 'unanswerable_accuracy' : 'unanswerable_behavior_correct', 'Missing-answer handling', 'How often questions without supporting evidence were refused safely.'],
                ].map(([key, label, explanation]) => <div className="metric-card small" key={key}><span>{label}</span><strong>{typeof metrics[key] === 'number' ? metrics[key].toFixed(3) : '—'}</strong><p>{explanation}</p></div>)}
              </div>
              <div className="answer-metrics"><div><strong>Measured in this run</strong><p>Retrieval metrics are calculated from source IDs or source documents.</p></div><div><strong>Automatic estimate</strong><p>Answer overlap and faithfulness fields are heuristics, not definitive factual accuracy.</p></div></div>
              <div className="raw-results"><h3>Question results</h3>{selected.raw_results.map((result) => <details key={result.question_id}><summary><span>{result.question}</span><span className={String(result.answer_metrics.citation_correct) === 'true' ? 'pass' : 'review'}>{String(result.answer_metrics.citation_correct) === 'true' ? 'Citation check passed' : 'Review'}</span></summary><div className="result-detail"><strong>Generated answer</strong><p>{result.answer}</p><strong>Response time</strong><p>{result.latency_ms.toFixed(0)} ms</p></div></details>)}</div>
            </>
          )}
        </div>
      </section>

      {runs.length > 0 && <section className="panel"><div className="panel-head"><div><span className="eyebrow">History</span><h2>Saved evaluation runs</h2></div></div><div className="run-list">{runs.map((run) => <button key={run.run_id} onClick={() => setSelected(run)} className={selected?.run_id === run.run_id ? 'active' : ''}><strong>{run.retrieval_strategy}</strong><span>{new Date(run.date).toLocaleString()}</span><span>Top {run.top_k}</span></button>)}</div></section>}
    </div>
  )
}
