export type DocumentRecord = {
  document_id: string
  source_filename: string
  original_extension: string
  file_size?: number
  category?: string
  page_count?: number | null
  sha256: string
  chunk_count: number
  ingestion_status: 'indexed' | 'failed' | 'deleted'
  ingestion_timestamp: string
  document_version: string
  error?: string | null
  chunks?: Array<{ chunk_id: string; text: string; page_number?: number | null }>
  duplicate?: boolean
}

export type RetrievedChunk = {
  chunk_id: string
  document_id: string
  source_filename: string
  page_number?: number | null
  text: string
  score: number
  rank: number
}

export type ConversationSummary = {
  id: string
  title: string
  created_at: string
  updated_at: string
}

export type ContradictionStatement = {
  source_filename: string
  page_number?: number | null
  section?: string | null
  chunk_id: string
  excerpt: string
}

export type ContradictionDetails = {
  detected: boolean
  summary: string
  statements: ContradictionStatement[]
}

export type ConversationMessage = {
  id: string
  conversation_id: string
  role: 'user' | 'assistant'
  content: string
  citations: string
  retrieved_chunks?: string
  contradiction?: string | null
  evidence_status?: string | null
  retrieval_mode?: string | null
  model?: string | null
  latency_ms: string
  created_at: string
}

export type Conversation = ConversationSummary & {
  messages: ConversationMessage[]
}

export type QueryResponse = {
  answer: string
  citations: Array<{ source_filename: string; page_number?: number | null; chunk_id: string }>
  retrieved_chunks: RetrievedChunk[]
  retrieval_mode: string
  evidence_status: 'supported' | 'insufficient' | 'contradictory' | 'error'
  confidence: 'measured' | 'not_measured'
  contradiction?: ContradictionDetails | null
  latency_ms: Record<string, number>
  model: string
}

export type EvaluationRun = {
  run_id: string
  date: string
  status: string
  dataset_version: string
  question_count?: number
  answerable_count?: number
  unanswerable_count?: number
  retrieval_strategy: string
  top_k: number
  metrics: Record<string, number>
  latency: Record<string, { count: number; mean_ms: number; p50_ms: number; p95_ms: number; p99_ms?: number | null }>
  raw_results: Array<{
    question_id: string
    question: string
    answer: string
    citations: unknown[]
    evidence_status: string
    answer_metrics: Record<string, number | boolean>
    latency_ms: number
  }>
}
