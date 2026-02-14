type CommitRow = {
  sha: string;
  message: string;
  risk_score: number;
  url?: string;
};

export default function CommitCorrelation({ commits }: { commits: CommitRow[] }) {
  return (
    <div className="rounded-lg border border-slate-700 bg-slate-900 p-4">
      <h3 className="mb-3 font-semibold">Commit Correlation</h3>
      <div className="space-y-2">
        {commits.map((commit) => (
          <div key={commit.sha} className="rounded border border-slate-700 p-2 text-sm">
            <div className="flex items-center justify-between">
              <span className="font-mono">{commit.sha.slice(0, 7)}</span>
              <span className="text-xs text-slate-300">risk {commit.risk_score.toFixed(2)}</span>
            </div>
            <p className="mt-1">{commit.message}</p>
            {commit.url ? (
              <a className="mt-1 inline-block text-cyan-300" href={commit.url} target="_blank" rel="noreferrer">
                Open commit
              </a>
            ) : null}
          </div>
        ))}
      </div>
    </div>
  );
}
