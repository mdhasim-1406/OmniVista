import type { Hypothesis } from "../../api/types";

const VERIFY_COLORS: Record<string, { bg: string; text: string; label: string }> = {
  confirmed: { bg: "bg-emerald-500/15", text: "text-emerald-400", label: "Confirmed" },
  inconclusive: { bg: "bg-yellow-500/15", text: "text-yellow-400", label: "Inconclusive" },
  denied: { bg: "bg-red-500/15", text: "text-red-400", label: "Denied" },
  pending: { bg: "bg-slate-500/15", text: "text-slate-400", label: "Pending" },
};

export default function HypothesisCard({ hypothesis }: { hypothesis: Hypothesis }) {
  const verify = VERIFY_COLORS[hypothesis.verification_status] ?? VERIFY_COLORS.pending;
  const pct = Math.round(hypothesis.confidence * 100);

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4 transition-all hover:border-slate-700">
      {/* Header */}
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="flex h-6 w-6 items-center justify-center rounded-full bg-cyan-500/15 text-xs font-bold text-cyan-300">
            {hypothesis.rank}
          </span>
          <h4 className="font-semibold text-slate-100 text-sm">{hypothesis.title}</h4>
        </div>
        <span className={`rounded-full px-2 py-0.5 text-[10px] font-medium ${verify.bg} ${verify.text}`}>
          {verify.label}
        </span>
      </div>

      {/* Description */}
      <p className="mt-2 text-sm text-slate-400 leading-relaxed">{hypothesis.description}</p>

      {/* Confidence bar */}
      <div className="mt-3 flex items-center gap-2">
        <div className="h-1.5 flex-1 rounded-full bg-slate-800 overflow-hidden">
          <div
            className={`h-full rounded-full transition-all ${pct >= 70 ? "bg-emerald-400" : pct >= 40 ? "bg-yellow-400" : "bg-red-400"}`}
            style={{ width: `${pct}%` }}
          />
        </div>
        <span className="text-xs text-slate-500 font-medium">{pct}%</span>
      </div>

      {/* Affected files */}
      {hypothesis.affected_files.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1">
          {hypothesis.affected_files.map((f) => (
            <span key={f} className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-mono text-slate-400">{f}</span>
          ))}
        </div>
      )}

      {/* Verification reasoning */}
      {hypothesis.verification_reasoning && (
        <p className="mt-2 text-xs text-slate-500 italic">"{hypothesis.verification_reasoning}"</p>
      )}
    </div>
  );
}
