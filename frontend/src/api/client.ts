import axios from "axios";
import type {
  HealthResponse,
  Incident,
  Investigation,
  InvestigationSummary,
  MetricsResponse,
  TraceStep,
} from "./types";

const BASE = "http://localhost:8001";

const api = axios.create({ baseURL: `${BASE}/api/v1` });

api.interceptors.response.use(
  (r) => r,
  (err) => {
    const msg = err?.response?.data?.detail ?? err?.response?.data?.error?.message ?? "API request failed";
    return Promise.reject(new Error(msg));
  }
);

/* ── Incidents ── */
export async function getIncidents(page = 1, pageSize = 20) {
  const { data } = await api.get<{ incidents: Incident[]; total: number; page: number; page_size: number }>(
    `/incidents?page=${page}&page_size=${pageSize}`
  );
  return data;
}

export async function getIncident(id: string) {
  const { data } = await api.get<Incident>(`/incidents/${id}`);
  return data;
}

export async function createIncident(payload: {
  raw_error: string;
  source?: string;
  repo_url?: string;
  branch?: string;
  metadata?: Record<string, unknown>;
}) {
  const { data } = await api.post<Incident>("/incidents", payload);
  return data;
}

export async function triggerInvestigation(incidentId: string) {
  const { data } = await api.post<{ investigation_id: string; correlation_id: string; message: string }>(
    `/incidents/${incidentId}/investigate`
  );
  return data;
}

/* ── Investigations ── */
export async function getIncidentInvestigations(incidentId: string) {
  const { data } = await api.get<InvestigationSummary[]>(`/incidents/${incidentId}/investigations`);
  return data;
}

export async function getInvestigation(id: string) {
  const { data } = await api.get<Investigation>(`/investigations/${id}`);
  return data;
}

export async function getTrace(id: string) {
  const { data } = await api.get<TraceStep[]>(`/investigations/${id}/trace`);
  return data;
}

/* ── Metrics & Health ── */
export async function getMetrics() {
  const { data } = await api.get<MetricsResponse>("/metrics");
  return data;
}

export async function getHealth() {
  // health is mounted at app root, not under /api/v1
  const { data } = await axios.get<HealthResponse>(`${BASE}/health`);
  return data;
}

/* ── Knowledge ── */
export async function submitResolution(payload: Record<string, unknown>) {
  const { data } = await api.post("/knowledge/resolutions", payload);
  return data;
}

export async function searchSimilar(error: string) {
  const { data } = await api.get(`/knowledge/similar?error=${encodeURIComponent(error)}`);
  return data;
}
