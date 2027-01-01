import { useMemo, useState } from "react";
import { Download } from "lucide-react";
import { ActivityTimeline } from "../frontend/langflow-skill-viewer/agents/activity/ActivityTimeline";
import { Conversation } from "../frontend/langflow-skill-viewer/agents/activity/conversation";
import { UsageCharts } from "../frontend/langflow-skill-viewer/agents/activity/usage";
import { RuntimeRecords } from "../frontend/langflow-skill-viewer/agents/activity/telemetry";
import { StatusBadge } from "../frontend/langflow-skill-viewer/agents/activity/components";
import { conversationRows, scopedProjection, downloadActivity } from "../frontend/langflow-skill-viewer/agents/activity/utils";
import type { ActivityScope, ExportContext } from "../frontend/langflow-skill-viewer/agents/activity/models";
import type { AgentTraceArtifact } from "./models";

/** Read-only presentation. The host supplies snapshots; this component never fetches or starts work. */
export function AgentTraceViewer({ artifact }: { artifact: AgentTraceArtifact }) {
  const identity = JSON.stringify(artifact.runs.map(value => value.run.id));
  return <TraceSelection key={identity} artifact={artifact} />;
}

function TraceSelection({ artifact }: { artifact: AgentTraceArtifact }) {
  const [selected, setSelected] = useState(artifact.runs[0]?.run.id ?? "");
  const [scope, setScope] = useState<ActivityScope>({});
  const details = useMemo(() => Object.fromEntries(artifact.runs.map(value => [value.run.id, value])), [artifact]);
  const rows = useMemo(() => Object.fromEntries(artifact.runs.map(value =>
    [value.run.id, conversationRows(value.projection, value.run.native_session)])), [artifact]);
  // Freeze open intervals at their own capture clock for an offline snapshot.
  // Keep the original projections and execution status unchanged for export.
  const timelineRows = useMemo(() => Object.fromEntries(Object.entries(rows).map(([id, entries]) => [
    id, entries.map(row => ({...row, turns: row.turns.map(turn => ({...turn, ended: turn.ended ?? artifact.captured_at}))})),
  ])), [rows, artifact.captured_at]);
  const detail = details[selected];
  const projection = useMemo(() => detail ? scopedProjection(detail.projection, scope) : undefined, [detail, scope]);
  const run = detail?.run;
  const context: ExportContext | undefined = run && {
    run_id: run.id, execution_id: run.execution, node_id: run.node,
    provider: run.provider, model: scope.thread && scope.thread !== run.native_session
      ? projection?.cost.model ?? null : run.model,
    native_session: run.native_session, scope, capture_state: run.stream_state,
    capture_reason: run.reason, truncated: detail.truncated,
  };
  let start = Date.parse(artifact.captured_at), end = start;
  const include = (at: string) => { const stamp = Date.parse(at); if (Number.isFinite(stamp)) { start = Math.min(start, stamp); end = Math.max(end, stamp); } };
  for (const value of artifact.runs) {
    include(value.run.started); include(value.run.ended ?? artifact.captured_at);
    for (const turn of value.projection.turns) { include(turn.started); include(turn.ended ?? artifact.captured_at); }
  }
  end = Math.max(start + 1, end);
  const label = scope.turn ? "Turn" : scope.thread ? "Conversation" : "Run";
  return <section className="agent-trace-viewer min-w-0 space-y-6 p-4 text-foreground" aria-label="Agent run trace">
    <header className="flex flex-wrap items-start justify-between gap-3 border-b pb-4">
      <div>
        <h1 className="text-base font-semibold">Agent trace</h1>
        <p className="mt-1 text-xs text-muted-foreground">{artifact.source.application} · Snapshot received {new Date(artifact.captured_at).toLocaleString()}</p>
      </div>
      <div className="max-w-xs text-right">
        <button type="button" className="inline-flex items-center gap-2 rounded-md border px-3 py-2 text-sm hover:bg-muted"
          onClick={() => downloadActivity(JSON.stringify(artifact, null, 2), "agent-run-trace.json", "application/json")}>
          <Download size={14} aria-hidden="true" /> Save trace artifact
        </button>
        <p className="mt-1 text-xs text-muted-foreground">May contain private messages, tool output and paths. Review before sharing.</p>
      </div>
    </header>
    {artifact.source.timing_note && <p className="text-xs text-muted-foreground">{artifact.source.timing_note}</p>}
    {!artifact.runs.length ? <p>No captured agent invocations in this artifact.</p> : <ActivityTimeline
      runs={artifact.runs.map(value => value.run)} rowsByRun={timelineRows} loadedRuns={new Set(Object.keys(details))}
      selected={selected} scope={scope} start={start} end={end}
      runLabel={value => value.node_label || value.node || value.id}
      onSelect={(id, next = {}) => { setSelected(id); setScope(next); }} />}
    {artifact.runs.length > 0 && <p className="text-xs text-muted-foreground">Open intervals extend to the captured snapshot clock; this does not imply completion.</p>}
    {detail && projection && context && <article className="min-w-0 space-y-8" aria-label="Selected agent trace details">
      <section className="space-y-3 rounded-md border p-4">
        <nav className="flex flex-wrap gap-2 text-xs text-muted-foreground" aria-label="Trace scope">
          <button type="button" className="underline underline-offset-4" onClick={() => setScope({})} aria-current={!scope.thread ? "page" : undefined}>All activity</button>
          {scope.thread && <button type="button" className="break-all underline underline-offset-4" onClick={() => setScope({thread: scope.thread})}>/ {rows[selected]?.find(row => row.id === scope.thread)?.title ?? scope.thread}</button>}
          {scope.turn && <span className="break-all">/ {scope.turn}</span>}
        </nav>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold">{run!.node_label || run!.node || "Invocation"}</h2>
          <StatusBadge status={run!.status} />
        </div>
        <p className="text-xs text-muted-foreground">Provider {run!.provider || "unknown"} · Model {context.model || "unconfirmed"} · Captured stream: {run!.stream_state}</p>
        <p className="text-xs text-muted-foreground">Time source: {detail.projection.clock}</p>
        <p className="text-xs text-muted-foreground">Capture completeness describes retained evidence, not whether the task succeeded.</p>
        {run!.reason && <p role="status" className="text-sm">Capture note: {run!.reason}</p>}
        {detail.truncated && <p role="alert" className="text-sm">This invocation exceeds the retained detail limit. Evidence is partial.</p>}
        <details className="text-xs text-muted-foreground"><summary className="cursor-pointer">Source identities</summary>
          <pre className="mt-2 overflow-auto whitespace-pre-wrap break-all">{JSON.stringify({source: artifact.source, run_id: run!.id, runner_run_id: run!.runner_run_id, native_session: run!.native_session, execution_id: run!.execution}, null, 2)}</pre>
        </details>
      </section>
      <UsageCharts key={`usage:${selected}:${scope.thread}:${scope.turn}`} projection={projection} scopeLabel={label} running={false} />
      <p className="text-xs text-muted-foreground">{projection.cost_reason} Cached input is part of input; reasoning is part of output.</p>
      <RuntimeRecords key={`records:${selected}:${scope.thread}:${scope.turn}`} records={projection.telemetry} coverage={projection.telemetry_coverage} context={context} />
      {!!projection.diagnostics?.length && <details className="rounded-md border p-3 text-xs"><summary className="cursor-pointer">Capture diagnostics ({projection.diagnostics.length})</summary><pre className="mt-2 overflow-auto whitespace-pre-wrap break-all">{JSON.stringify(projection.diagnostics, null, 2)}</pre></details>}
      <Conversation key={`conversation:${selected}:${scope.thread}:${scope.turn}`} projection={projection} context={context} referenceClock={artifact.captured_at} />
    </article>}
  </section>;
}
