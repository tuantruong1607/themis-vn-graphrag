export interface CitationItem {
  evidence_id: string;
  quote?: string;
  source?: string;
  score?: number;
}

export interface CaseFactSheet {
  project_name?: string | null;
  industry?: string | null;
  project_group?: "Nhóm I" | "Nhóm II" | "Nhóm III" | "Nhóm IV" | null;
  capacity?: string | null;
  location?: string | null;
  has_sensitive_factors?: boolean | null;
  has_dtm?: boolean | null;
  has_gpmt?: boolean | null;
  custom_facts?: Record<string, any>;
}

export interface RetrievalMetadata {
  method: string;
  top_k: number;
  latency_ms: number;
  graph_hops: number;
  total_latency_ms?: number;
  cached?: boolean;
  cache_similarity?: number;
  case_facts?: CaseFactSheet;
}

export interface QueryResponse {
  answer: string;
  citations: CitationItem[];
  retrieval: RetrievalMetadata;
  abstained: boolean;
  request_id: string;
}

export interface EvidenceDetail {
  evidence_id: string;
  content: string;
  score: number;
  source_row_ids: number[];
  entities: string[];
  relationships: string[];
  law_id?: string | null;
  law_name?: string | null;
  document_number?: string | null;
  official_source_url?: string | null;
  metadata_status: "verified_heading" | "unclassified";
  chapter_number?: string | null;
  chapter_title?: string | null;
  article_number?: number | null;
  article_title?: string | null;
  clause_number?: number | null;
}

export interface HealthStatus {
  status: string;
  neo4j_uri?: string;
  chunks_count?: number;
  entities_count?: number;
  mentions_count?: number;
  graph_relationships_count?: number;
  vector_index?: string;
  error?: string;
}

export interface SessionItem {
  session_id: string;
  title: string;
  category: string;
  created_at: number;
  updated_at: number;
  message_count: number;
}

export interface SessionMessage {
  id: string;
  session_id: string;
  role: "user" | "themis";
  content: string;
  citations: CitationItem[];
  retrieval: RetrievalMetadata;
  created_at: number;
}

export interface SessionDetail extends SessionItem {
  messages: SessionMessage[];
  fact_sheet: CaseFactSheet;
}

export interface BenchmarkMetrics {
  count: number;
  hit_at_1?: number;
  hit_at_3?: number;
  hit_at_5?: number;
  all_required_at_5?: number;
  mrr?: number;
  avg_top_similarity?: number;
}

export interface BenchmarkStrategySummary {
  overall_answerable: BenchmarkMetrics;
  factoid: BenchmarkMetrics;
  multihop: BenchmarkMetrics;
  unanswerable: BenchmarkMetrics;
  latency_ms: {
    mean: number;
    p50: number;
    p95: number;
  };
}

export interface BenchmarkReport {
  metadata: {
    benchmark_name: string;
    benchmark_version: string;
    evaluated_at: string;
    total_questions: number;
    top_k: number;
  };
  summary: {
    vector: BenchmarkStrategySummary;
    vector_cypher: BenchmarkStrategySummary;
  };
  results_by_case: unknown[];
}
