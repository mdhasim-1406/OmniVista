import { useState } from "react";
import { useMutation } from "@tanstack/react-query";

import { searchSimilar } from "../api/client";

export default function KnowledgePage() {
  const [errorText, setErrorText] = useState("");
  const query = useMutation({ mutationFn: searchSimilar });

  return (
    <div className="space-y-4">
      <h2 className="text-xl font-semibold">Knowledge Search</h2>
      <textarea
        className="h-40 w-full rounded border border-slate-700 bg-slate-900 p-3"
        value={errorText}
        onChange={(event) => setErrorText(event.target.value)}
      />
      <button
        className="rounded bg-cyan-700 px-4 py-2"
        onClick={() => query.mutate(errorText)}
      >
        Search Similar
      </button>
      <pre className="rounded border border-slate-800 bg-slate-900 p-4 text-sm">
        {JSON.stringify(query.data ?? [], null, 2)}
      </pre>
    </div>
  );
}
