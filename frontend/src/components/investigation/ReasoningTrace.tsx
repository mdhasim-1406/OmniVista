import { useState } from "react";
import type { TraceStep } from "../../api/types";

const STAGE_CONFIG: Record<string, { icon: string; color: string; bg: string; border: string }> = {
  CLASSIFICATION: { icon: "🔎", color: "text-blue-400", bg: "bg-blue-500/10", border: "border-blue-500/30" },
  MEMORY_LOOKUP: { icon: "🧠", color: "text-purple-400", bg: "bg-purple-500/10", border: "border-purple-500/30" },
  CONTEXT_GATHERING: { icon: "📂", color: "text-indigo-400", bg: "bg-indigo-500/10", border: "border-indigo-500/30" },
  HYPOTHESIS_GENERATION: { icon: "💡", color: "text-amber-400", bg: "bg-amber-500/10", border: "border-amber-500/30" },
  HYPOTHESIS_VERIFICATION: { icon: "✅", color: "text-teal-400", bg: "bg-teal-500/10", border: "border-teal-500/30" },
  ROOT_CAUSE_SYNTHESIS: { icon: "🎯", color: "text-emerald-400", bg: "bg-emerald-500/10", border: "border-emerald-500/30" },
  LEARNING: { icon: "📚", color: "text-cyan-400", bg: "bg-cyan-500/10", border: "border-cyan-500/30" },
};

function getStageConfig(stage: string) {
  return STAGE_CONFIG[stage] ?? { icon: "•", color: "text-slate-400", bg: "bg-slate-500/10", border: "border-slate-500/30" };
}

function friendlyStage(stage: string) {
  return stage.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

function isSkipped(step: TraceStep) {
  return step.action?.toLowerCase().includes("skipped") || step.action?.toLowerCase().includes("degraded");
}

function isFailed(step: TraceStep) {
  return step.action?.toLowerCase().includes("failed") || step.action?.toLowerCase().includes("error");
}

export default function ReasoningTrace({ steps }: { steps: TraceStep[] }) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  if (steps.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-700 p-8 text-center">
        <p className="text-slate-500">No trace steps recorded yet.</p>
      </div>
    );
  }

  return (
    <div className="relative">
      {/* Vertical timeline line */}
      <div className="absolute left-5 top-0 bottom-0 w-px bg-gradient-to-b from-cyan-500/40 via-slate-700 to-slate-800" />

      <div className="space-y-1">
        {steps.map((step, i) => {
          const cfg = getStageConfig(step.stage);
          const skipped = isSkipped(step);
          const failed = isFailed(step);
          const expanded = expandedId === step.id;

          // Status styling
          const statusColor = failed ? "border-red-500/30 bg-red-950/10" : skipped ? "border-yellow-500/30 bg-yellow-950/10" : `${cfg.border} ${cfg.bg}`;
          const dotColor = failed ? "bg-red-400" : skipped ? "bg-yellow-400" : "bg-emerald-400";

          return (
            <div key={step.id} className="relative pl-12">
              {/* Timeline dot */}
              <div className={`absolute left-3.5 top-5 h-3 w-3 rounded-full border-2 border-slate-900 ${dotColor} z-10`} />

              {/* Step card */}
              <div
                onClick={() => setExpandedId(expanded ? null : step.id)}
                className={`cursor-pointer rounded-xl border p-4 transition-all hover:shadow-lg ${statusColor} ${expanded ? "shadow-lg" : ""
                  }`}
              >
                {/* Header row */}
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 min-w-0">
                    <span className="text-lg shrink-0">{cfg.icon}</span>
                    <span className={`text-sm font-semibold ${cfg.color}`}>{friendlyStage(step.stage)}</span>
                    {i === steps.length - 1 && step.stage === "LEARNING" && (
                      <span className="rounded-full bg-cyan-500/15 px-2 py-0.5 text-[10px] font-medium text-cyan-300">FINAL</span>
                    )}
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    {step.duration_ms != null && step.duration_ms > 0 && (
                      <span className="text-xs text-slate-500">{step.duration_ms < 1000 ? `${step.duration_ms}ms` : `${(step.duration_ms / 1000).toFixed(1)}s`}</span>
                    )}
                    <svg className={`h-4 w-4 text-slate-500 transition-transform ${expanded ? "rotate-180" : ""}`} fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 9l-7 7-7-7" />
                    </svg>
                  </div>
                </div>

                {/* Action text */}
                <p className="mt-1.5 text-sm text-slate-300">{step.action}</p>

                {/* Meta row */}
                <div className="mt-2 flex flex-wrap gap-3 text-xs text-slate-500">
                  {step.model_used && step.model_used !== "fallback" && (
                    <span className="rounded bg-slate-800/80 px-1.5 py-0.5 font-mono">
                      {step.model_used.split("/").pop()?.replace(":free", "") ?? step.model_used}
                    </span>
                  )}
                  {step.tokens_used > 0 && <span>{step.tokens_used} tokens</span>}
                  {step.cost_cents > 0 && <span>${step.cost_cents.toFixed(4)}</span>}
                  {step.was_cached && <span className="text-emerald-400">cached</span>}
                </div>

                {/* Expanded details */}
                {expanded && (
                  <div className="mt-4 space-y-3 border-t border-slate-700/50 pt-3">
                    {step.reasoning && (
                      <div>
                        <p className="text-xs font-medium text-slate-400 uppercase mb-1">Reasoning</p>
                        <p className="text-sm text-slate-300 leading-relaxed">{step.reasoning}</p>
                      </div>
                    )}
                    {step.result_data && Object.keys(step.result_data).length > 0 && (
                      <div>
                        <p className="text-xs font-medium text-slate-400 uppercase mb-1">Result Data</p>
                        <pre className="overflow-x-auto rounded-lg bg-slate-950 p-3 text-xs text-slate-300 font-mono">
                          {JSON.stringify(step.result_data, null, 2)}
                        </pre>
                      </div>
                    )}
                    {step.result_summary && (
                      <div>
                        <p className="text-xs font-medium text-slate-400 uppercase mb-1">Summary</p>
                        <p className="text-sm text-slate-300">{step.result_summary}</p>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
