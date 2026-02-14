import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useParams, Link } from "react-router-dom";

import { getIncident, getIncidentInvestigations, getInvestigation, triggerInvestigation } from "../api/client";
import ReasoningTrace from "../components/investigation/ReasoningTrace";
import HypothesisCard from "../components/investigation/HypothesisCard";

const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: "bg-red-500/20 text-red-300 border border-red-500/30",
  HIGH: "bg-orange-500/20 text-orange-300 border border-orange-500/30",
  MEDIUM: "bg-yellow-500/20 text-yellow-300 border border-yellow-500/30",
  LOW: "bg-green-500/20 text-green-300 border border-green-500/30",
};

type Tab = "overview" | "trace";

export default function IncidentPage() {
  const { incidentId } = useParams<{ incidentId: string }>();
  const [tab, setTab] = useState<Tab>("overview");
  const [selectedInvId, setSelectedInvId] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const incidentQ = useQuery({
    queryKey: ["incident", incidentId],
    queryFn: () => getIncident(incidentId!),
    enabled: !!incidentId,
  });

  const investigationsQ = useQuery({
    queryKey: ["investigations", incidentId],
    queryFn: () => getIncidentInvestigations(incidentId!),
    enabled: !!incidentId,
  });

  const activeInvId = selectedInvId ?? investigationsQ.data?.[0]?.id ?? null;

  const investigationQ = useQuery({
    queryKey: ["investigation", activeInvId],
    queryFn: () => getInvestigation(activeInvId!),
    enabled: !!activeInvId,
    refetchInterval: (query) => query.state.data?.status === "RUNNING" ? 3000 : false,
  });

  const investigate = useMutation({
    mutationFn: () => triggerInvestigation(incidentId!),
    onSuccess: (data) => {
      setSelectedInvId(data.investigation_id);
      queryClient.invalidateQueries({ queryKey: ["investigations", incidentId] });
      setTab("trace");
    },
  });

  const incident = incidentQ.data;
  const investigation = investigationQ.data;
  const investigations = investigationsQ.data ?? [];

  if (incidentQ.isLoading) return <div className="text-slate-400 py-12 text-center">Loading…</div>;
  if (!incident) return <div className="text-slate-400 py-12 text-center">Incident not found.</div>;

  return (
    <div className="space-y-6">
      {/* Breadcrumb */}
      <nav className="text-sm text-slate-500">
        <Link to="/" className="hover:text-cyan-300 transition-colors">Dashboard</Link>
        <span className="mx-2">›</span>
        <span className="text-slate-300">{incident.title}</span>
      </nav>

      {/* ── Header ── */}
      <section className="rounded-xl border border-slate-800 bg-gradient-to-br from-slate-900 to-slate-800/30 p-6">
        <div className="flex items-start justify-between gap-4">
          <div className="min-w-0 flex-1">
            <h2 className="text-xl font-bold text-slate-100">{incident.title}</h2>
            <div className="mt-3 flex flex-wrap gap-2">
              <span className={`rounded-md px-2.5 py-1 text-xs font-medium ${SEVERITY_COLORS[incident.severity ?? ""] ?? "bg-slate-800 text-slate-400"}`}>
                {incident.severity ?? "UNSET"}
              </span>
              <span className="rounded-md bg-slate-800 px-2.5 py-1 text-xs text-slate-300">{incident.status}</span>
              {incident.language && <span className="rounded-md bg-slate-800 px-2.5 py-1 text-xs text-slate-300">{incident.language}</span>}
              <span className="rounded-md bg-slate-800 px-2.5 py-1 text-xs text-slate-400">{incident.occurrence_count}× seen</span>
            </div>
          </div>

          <button
            onClick={() => investigate.mutate()}
            disabled={investigate.isPending}
            className="shrink-0 rounded-lg bg-cyan-600 px-5 py-2.5 text-sm font-medium text-white transition-all hover:bg-cyan-500 disabled:opacity-50 disabled:cursor-not-allowed shadow-lg shadow-cyan-600/20 hover:shadow-cyan-500/30"
          >
            {investigate.isPending ? "Starting…" : "🔍 Investigate"}
          </button>
        </div>
        {investigate.isError && (
          <p className="mt-3 text-sm text-red-400">
            {investigate.error instanceof Error ? investigate.error.message : "Failed to start investigation"}
          </p>
        )}
      </section>

      {/* ── Tabs ── */}
      <div className="flex gap-1 rounded-lg bg-slate-800/50 p-1">
        {(["overview", "trace"] as Tab[]).map((t) => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`flex-1 rounded-md px-4 py-2 text-sm font-medium transition-all ${tab === t ? "bg-slate-700 text-white shadow" : "text-slate-400 hover:text-slate-200"
              }`}
          >
            {t === "overview" ? "Overview" : "Reasoning Trace"}
          </button>
        ))}
      </div>

      {/* ── Overview Tab ── */}
      {tab === "overview" && (
        <div className="space-y-6">
          {/* Raw error */}
          <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
            <h3 className="mb-3 text-sm font-semibold text-slate-400 uppercase tracking-wide">Raw Error</h3>
            <pre className="overflow-x-auto rounded-lg bg-slate-950 p-4 text-sm text-red-300 font-mono leading-relaxed">
              {incident.raw_error}
            </pre>
          </section>

          {/* Investigation list */}
          <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
            <h3 className="mb-3 text-sm font-semibold text-slate-400 uppercase tracking-wide">
              Investigations ({investigations.length})
            </h3>
            {investigations.length === 0 ? (
              <p className="text-sm text-slate-500 py-4 text-center">
                No investigations yet. Click <span className="text-cyan-400">Investigate</span> to start one.
              </p>
            ) : (
              <div className="space-y-2">
                {investigations.map((inv) => (
                  <div
                    key={inv.id}
                    onClick={() => { setSelectedInvId(inv.id); setTab("trace"); }}
                    className={`cursor-pointer rounded-lg border p-3 transition-all hover:border-cyan-500/40 ${inv.id === activeInvId ? "border-cyan-600/50 bg-cyan-950/20" : "border-slate-700 bg-slate-800/30"
                      }`}
                  >
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <span className={`inline-block h-2 w-2 rounded-full ${inv.status === "COMPLETED" ? "bg-emerald-400" : inv.status === "RUNNING" ? "bg-yellow-400 animate-pulse" : "bg-red-400"
                          }`} />
                        <span className="text-sm font-medium">{inv.status}</span>
                      </div>
                      <span className="text-xs text-slate-500">{inv.duration_ms ? `${(inv.duration_ms / 1000).toFixed(1)}s` : "—"}</span>
                    </div>
                    {inv.root_cause && (
                      <p className="mt-1.5 text-sm text-slate-300 truncate">{inv.root_cause}</p>
                    )}
                    <div className="mt-1 flex gap-3 text-xs text-slate-500">
                      <span>confidence {inv.confidence ? `${(inv.confidence * 100).toFixed(0)}%` : "—"}</span>
                      <span>cost ${inv.total_cost_cents.toFixed(4)}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}

      {/* ── Reasoning Trace Tab ── */}
      {tab === "trace" && (
        <div className="space-y-6">
          {/* Investigation summary banner */}
          {investigation && (
            <section className={`rounded-xl border p-5 ${investigation.status === "COMPLETED"
                ? "border-emerald-500/30 bg-emerald-950/20"
                : investigation.status === "RUNNING"
                  ? "border-yellow-500/30 bg-yellow-950/20"
                  : "border-red-500/30 bg-red-950/20"
              }`}>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <span className={`inline-block h-3 w-3 rounded-full ${investigation.status === "COMPLETED" ? "bg-emerald-400" :
                      investigation.status === "RUNNING" ? "bg-yellow-400 animate-pulse" : "bg-red-400"
                    }`} />
                  <span className="font-semibold">{investigation.status}</span>
                </div>
                <div className="flex gap-4 text-sm text-slate-400">
                  {investigation.duration_ms && <span>{(investigation.duration_ms / 1000).toFixed(1)}s</span>}
                  <span>{investigation.total_tokens} tokens</span>
                  <span>${investigation.total_cost_cents.toFixed(4)}</span>
                </div>
              </div>
              {investigation.root_cause && (
                <div className="mt-4 rounded-lg bg-black/20 p-4">
                  <p className="text-sm font-medium text-emerald-300">Root Cause: {investigation.root_cause}</p>
                  {investigation.fix_suggestion && (
                    <p className="mt-2 text-sm text-slate-300">💡 {investigation.fix_suggestion}</p>
                  )}
                  {investigation.confidence != null && (
                    <div className="mt-3 flex items-center gap-2">
                      <div className="h-1.5 flex-1 rounded-full bg-slate-700 overflow-hidden">
                        <div className="h-full rounded-full bg-emerald-400 transition-all" style={{ width: `${investigation.confidence * 100}%` }} />
                      </div>
                      <span className="text-xs text-emerald-300 font-medium">{(investigation.confidence * 100).toFixed(0)}%</span>
                    </div>
                  )}
                </div>
              )}
            </section>
          )}

          {/* Trace timeline */}
          <ReasoningTrace steps={investigation?.trace_steps ?? []} />

          {/* Hypotheses */}
          {investigation?.hypotheses && investigation.hypotheses.length > 0 && (
            <section>
              <h3 className="mb-3 text-sm font-semibold text-slate-400 uppercase tracking-wide">
                Hypotheses ({investigation.hypotheses.length})
              </h3>
              <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                {investigation.hypotheses.map((h) => (
                  <HypothesisCard key={h.id} hypothesis={h} />
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
