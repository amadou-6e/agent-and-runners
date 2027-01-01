import { useRef, useState } from "react";
import { Upload } from "lucide-react";
import { AgentTraceViewer } from "./AgentTraceViewer";
import { MAX_TRACE_BYTES, parseTraceArtifact, type AgentTraceArtifact } from "./models";

/** Offline artifact entry point. Files stay in memory and are never uploaded or persisted. */
export function TraceWorkbench() {
  const [artifact, setArtifact] = useState<AgentTraceArtifact>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const generation = useRef(0);
  return <main className="agent-trace-viewer h-full overflow-auto bg-background text-foreground">
    <div className="flex flex-wrap items-center justify-between gap-3 border-b p-4">
      <div><h1 className="text-base font-semibold">Trace inspector</h1><p className="mt-1 text-sm text-muted-foreground">Open a saved agent trace. Files remain on this device.</p></div>
      <label className="relative inline-flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 text-sm hover:bg-muted focus-within:ring-2 focus-within:ring-ring">
        <Upload size={14} aria-hidden="true" /> {busy ? "Reading trace…" : "Open trace artifact"}
        <input aria-label="Open trace artifact" className="absolute inset-0 w-full cursor-pointer opacity-0" type="file" accept=".json,application/json" onChange={async event => {
          const file = event.currentTarget.files?.[0];
          event.currentTarget.value = "";
          if (!file) return;
          const current = ++generation.current;
          setBusy(true); setError("");
          try {
            if (file.size > MAX_TRACE_BYTES) throw new Error("Trace exceeds the 16 MiB import limit.");
            const parsed = parseTraceArtifact(await file.text());
            if (current === generation.current) setArtifact(parsed);
          } catch (failure) {
            if (current === generation.current) setError(failure instanceof Error ? failure.message : "Unable to read this file.");
          } finally { if (current === generation.current) setBusy(false); }
        }} />
      </label>
    </div>
    {error && <p role="alert" className="m-4 rounded-md border p-3 text-sm">{error} {artifact ? "The previous trace is still displayed." : "Choose another file to retry."}</p>}
    {artifact ? <AgentTraceViewer artifact={artifact} /> : <section className="mx-auto max-w-xl space-y-3 px-6 py-16">
      <h2 className="text-lg font-semibold">Retained activity, in context</h2>
      <p className="text-sm text-muted-foreground">Inspect agent conversations, tool calls, usage observations and runtime records from Laomedo or the runner chat. Opening a trace never starts an agent.</p>
      <p className="text-xs text-muted-foreground">Supports agent-anvil.agent-run-trace.v1 · JSON · up to 16 MiB. Job-run artifacts are a separate format.</p>
    </section>}
  </main>;
}
