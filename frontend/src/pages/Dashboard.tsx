import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { getHealth, getIncidents, getMetrics } from "../api/client";

const SEVERITY_COLORS: Record<string, string> = {
  CRITICAL: "bg-red-500/20 text-red-300 border border-red-500/30",
  HIGH: "bg-orange-500/20 text-orange-300 border border-orange-500/30",
  MEDIUM: "bg-yellow-500/20 text-yellow-300 border border-yellow-500/30",
  LOW: "bg-green-500/20 text-green-300 border border-green-500/30",
};

const STATUS_COLORS: Record<string, string> = {
  OPEN: "text-cyan-300",
  INVESTIGATING: "text-yellow-300",
  RESOLVED: "text-green-300",
  CLOSED: "text-slate-400",
};

function formatDuration(ms: number) {
  if (ms < 1000) return `${ms}ms`;
  return `${(ms / 1000).toFixed(1)}s`;
}

function timeAgo(dateStr: string) {
  const diff = Date.now() - new Date(dateStr).getTime();
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

export default function Dashboard() {
  const incidentsQ = useQuery({ queryKey: ["incidents"], queryFn: () => getIncidents(1, 20) });
  const metricsQ = useQuery({ queryKey: ["metrics"], queryFn: getMetrics });
  const healthQ = useQuery({ queryKey: ["health"], queryFn: getHealth, refetchInterval: 5000 });

  const incidents = incidentsQ.data?.incidents ?? [];
  const metrics = metricsQ.data;
  const health = healthQ.data;

  return (
    <div className="space-y-6">
      {/* ── Stat Cards ── */}
      <section className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <div className="rounded-xl border border-slate-800 bg-gradient-to-br from-slate-900 to-slate-800/50 p-5">
          <div className="flex items-center gap-2 text-sm text-slate-400">
            <span className={`inline-block h-2.5 w-2.5 rounded-full ${health?.status === "healthy" ? "bg-emerald-400 shadow-[0_0_6px_rgba(52,211,153,.6)]" : "bg-yellow-400 shadow-[0_0_6px_rgba(250,204,21,.6)]"}`} />
            System
          </div>
          <p className="mt-2 text-2xl font-bold">{health?.status === "healthy" ? "Healthy" : "Degraded"}</p>
          <p className="mt-1 text-xs text-slate-500">v{health?.version ?? "..."}</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-gradient-to-br from-slate-900 to-slate-800/50 p-5">
          <p className="text-sm text-slate-400">Total Incidents</p>
          <p className="mt-2 text-2xl font-bold">{metrics?.total_incidents ?? 0}</p>
          <p className="mt-1 text-xs text-slate-500">{metrics?.total_investigations ?? 0} investigations</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-gradient-to-br from-slate-900 to-slate-800/50 p-5">
          <p className="text-sm text-slate-400">Avg Duration</p>
          <p className="mt-2 text-2xl font-bold">{formatDuration(metrics?.avg_investigation_duration_ms ?? 0)}</p>
          <p className="mt-1 text-xs text-slate-500">per investigation</p>
        </div>

        <div className="rounded-xl border border-slate-800 bg-gradient-to-br from-slate-900 to-slate-800/50 p-5">
          <p className="text-sm text-slate-400">Total Cost</p>
          <p className="mt-2 text-2xl font-bold">${((metrics?.total_cost_cents ?? 0) / 100).toFixed(2)}</p>
          <p className="mt-1 text-xs text-slate-500">cache hit {((metrics?.cache_hit_rate ?? 0) * 100).toFixed(0)}%</p>
        </div>
      </section>

      {/* ── Investigation Status Breakdown ── */}
      {metrics?.investigations_by_status && Object.keys(metrics.investigations_by_status).length > 0 && (
        <section className="flex gap-3">
          {Object.entries(metrics.investigations_by_status).map(([status, count]) => (
            <div key={status} className="rounded-lg border border-slate-800 bg-slate-900 px-4 py-2 text-sm">
              <span className={status === "COMPLETED" ? "text-emerald-400" : status === "FAILED" ? "text-red-400" : "text-yellow-400"}>
                {count}
              </span>{" "}
              <span className="text-slate-400">{status.toLowerCase()}</span>
            </div>
          ))}
        </section>
      )}

      {/* ── Incident List ── */}
      <section>
        <h2 className="mb-4 text-lg font-semibold text-slate-200">Recent Incidents</h2>
        {incidents.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-700 p-12 text-center">
            <p className="text-slate-400">No incidents yet.</p>
            <p className="mt-1 text-sm text-slate-500">
              Submit an error via <code className="rounded bg-slate-800 px-1.5 py-0.5 text-cyan-300">POST /api/v1/incidents</code>
            </p>
          </div>
        ) : (
          <div className="space-y-2">
            {incidents.map((inc) => (
              <Link
                key={inc.id}
                to={`/incidents/${inc.id}`}
                className="group flex items-center gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-4 transition-all hover:border-cyan-500/40 hover:bg-slate-800/60"
              >
                {/* Severity badge */}
                <span className={`shrink-0 rounded-md px-2.5 py-1 text-xs font-medium ${SEVERITY_COLORS[inc.severity ?? ""] ?? "bg-slate-800 text-slate-400"}`}>
                  {inc.severity ?? "—"}
                </span>

                {/* Title & meta */}
                <div className="min-w-0 flex-1">
                  <h3 className="truncate font-medium text-slate-100 group-hover:text-cyan-200 transition-colors">{inc.title}</h3>
                  <div className="mt-1 flex gap-3 text-xs text-slate-500">
                    <span>{timeAgo(inc.created_at)}</span>
                    {inc.language && <span className="text-slate-600">•</span>}
                    {inc.language && <span>{inc.language}</span>}
                    <span className="text-slate-600">•</span>
                    <span>{inc.occurrence_count}×</span>
                  </div>
                </div>

                {/* Status */}
                <span className={`shrink-0 text-xs font-medium ${STATUS_COLORS[inc.status] ?? "text-slate-400"}`}>
                  {inc.status}
                </span>

                {/* Investigation indicator */}
                {inc.latest_investigation_status && (
                  <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs ${inc.latest_investigation_status === "COMPLETED" ? "bg-emerald-500/15 text-emerald-400" :
                      inc.latest_investigation_status === "RUNNING" ? "bg-yellow-500/15 text-yellow-400" :
                        "bg-red-500/15 text-red-400"
                    }`}>
                    {inc.latest_investigation_status === "COMPLETED" ? "✓ analyzed" :
                      inc.latest_investigation_status === "RUNNING" ? "⟳ running" : "✗ failed"}
                  </span>
                )}

                <svg className="h-4 w-4 shrink-0 text-slate-600 transition-transform group-hover:translate-x-0.5 group-hover:text-cyan-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
                </svg>
              </Link>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
