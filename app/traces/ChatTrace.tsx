import { useEffect, useMemo, useRef, useState } from "react";
import { Activity, ExternalLink, RefreshCw } from "lucide-react";
import { assistantRequest } from "../frontend/langflow-skill-viewer/assistant/api";
import type { ActivityPage, Message } from "../frontend/langflow-skill-viewer/assistant/models";
import { AgentTraceViewer } from "./AgentTraceViewer";
import { chatTrace } from "./chatAdapter";

/** Optional chat attachment. Reuses message polling; manual retry is an authenticated GET only. */
export function ChatTrace({conversation, provider, message, page, receivedAt, activityError}: {conversation: string; provider: string; message: Message; page?: ActivityPage; receivedAt?: string; activityError?: string}) {
  const [open, setOpen] = useState(false);
  const [retry, setRetry] = useState<{page: ActivityPage; receivedAt: string}>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const pending = useRef<AbortController>();
  const latest = useRef(page); latest.current = page;
  useEffect(() => { setRetry(undefined); setError(""); }, [page]);
  useEffect(() => () => pending.current?.abort(), []);
  const current = retry?.page ?? page;
  const capturedAt = retry?.receivedAt ?? receivedAt;
  const artifact = useMemo(() => current && capturedAt ? chatTrace(conversation, provider, message, current, capturedAt) : null, [conversation, provider, message, current, capturedAt]);
  return <section className="min-w-0 space-y-3" aria-label="Optional agent trace">
    <button type="button" aria-expanded={open} className="inline-flex items-center gap-2 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-muted hover:text-foreground" onClick={() => setOpen(value => !value)}>
      <Activity size={14} aria-hidden="true" /> {open ? "Hide trace" : "Inspect trace"}
    </button>
    {open && <div className="min-w-0 rounded-md border">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b px-4 py-2 text-xs">
        <a className="inline-flex items-center gap-1 underline underline-offset-4" href={`/traces?conversation=${encodeURIComponent(conversation)}&attempt=${encodeURIComponent(message.attempt_id)}`}>
          Standalone inspector <ExternalLink size={12} aria-hidden="true" />
        </a>
        <button type="button" disabled={busy} className="inline-flex items-center gap-1 rounded px-2 py-1 hover:bg-muted disabled:opacity-50" onClick={async () => {
          setBusy(true); setError("");
          const before = latest.current;
          const controller = new AbortController(); pending.current = controller;
          try {
            const result = await assistantRequest<ActivityPage>(`/conversations/${encodeURIComponent(conversation)}/activity?attempt=${encodeURIComponent(message.attempt_id)}&after=0`, undefined, controller.signal);
            if (!controller.signal.aborted && latest.current === before) setRetry({page: result, receivedAt: new Date().toISOString()});
          }
          catch { if (!controller.signal.aborted && latest.current === before) setError("Trace refresh failed. Check your local session, then retry. Retained evidence below may be stale."); }
          finally { if (!controller.signal.aborted) setBusy(false); }
        }}><RefreshCw size={12} aria-hidden="true" /> {busy ? "Refreshing…" : "Refresh trace"}</button>
      </div>
      {error && <p role="alert" className="p-4 text-sm">{error}</p>}
      {activityError && !retry && <p role="alert" className="p-4 text-sm">{activityError}</p>}
      {artifact ? <AgentTraceViewer artifact={artifact} /> : <p role="status" className="p-4 text-sm text-muted-foreground">No retained trace is available for this attempt. Capture may be unsupported or disabled; refreshing will not start a run.</p>}
    </div>}
  </section>;
}
