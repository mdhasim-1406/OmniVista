export interface Incident {
  id: string;
  fingerprint: string;
  title: string;
  raw_error: string;
  parsed_error: Record<string, unknown> | null;
  source: string;
  severity: string | null;
  status: string;
  language: string | null;
  framework: string | null;
  repo_url: string | null;
  branch: string | null;
  occurrence_count: number;
  first_seen_at: string;
  last_seen_at: string;
  metadata_: Record<string, unknown>;
  created_at: string;
  updated_at: string;
  investigation_count: number;
  latest_investigation_status: string | null;
}

export interface TraceStep {
  id: string;
  sequence: number;
  stage: string;
  action: string;
  input_summary: string | null;
  result_summary: string | null;
  result_data: Record<string, unknown> | null;
  model_used: string | null;
  tokens_used: number;
  cost_cents: number;
  reasoning: string | null;
  duration_ms: number | null;
  was_cached: boolean;
  self_correction_attempts: number;
  created_at: string;
  updated_at: string;
}

export interface Hypothesis {
  id: string;
  rank: number;
  title: string;
  description: string;
  confidence: number;
  evidence: Array<Record<string, unknown>>;
  affected_files: string[];
  verification_status: string;
  verification_reasoning: string | null;
}

export interface Investigation {
  id: string;
  incident_id: string;
  correlation_id: string;
  status: string;
  root_cause: string | null;
  fix_suggestion: string | null;
  confidence: number | null;
  total_cost_cents: number;
  total_tokens: number;
  models_used: string[];
  duration_ms: number | null;
  hypothesis_count: number;
  commits_analyzed: number;
  similar_incidents_found: number;
  from_cache: string;
  started_at: string | null;
  completed_at: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
  trace_steps: TraceStep[];
  hypotheses: Hypothesis[];
}

export interface InvestigationSummary {
  id: string;
  status: string;
  root_cause: string | null;
  confidence: number | null;
  duration_ms: number | null;
  total_cost_cents: number;
  created_at: string;
}

export interface HealthResponse {
  status: "healthy" | "degraded";
  checks: Record<string, string>;
  version: string;
  uptime_seconds: number;
}

export interface MetricsResponse {
  total_incidents: number;
  total_investigations: number;
  total_cost_cents: number;
  avg_investigation_duration_ms: number;
  model_usage: Record<string, number>;
  cache_hit_rate: number;
  investigations_by_status: Record<string, number>;
}
