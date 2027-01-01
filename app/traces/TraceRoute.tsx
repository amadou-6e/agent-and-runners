import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { assistantRequest } from "../frontend/langflow-skill-viewer/assistant/api";
import type { ActivityPage, ConversationDetail } from "../frontend/langflow-skill-viewer/assistant/models";
import { AgentTraceViewer } from "./AgentTraceViewer";
import { TraceWorkbench } from "./TraceWorkbench";
import { chatTrace } from "./chatAdapter";
import type { AgentTraceArtifact } from "./models";

/** App-specific authenticated route; the exported viewer has no dependency on this loader. */
export function TraceRoute() {
  const [params] = useSearchParams();
  const conversation = params.get("conversation"), attempt = params.get("attempt");
  return conversation && attempt
    ? <ChatTraceRoute key={`${conversation}:${attempt}`} conversation={conversation} attempt={attempt} />
    : <TraceWorkbench />;
}

function ChatTraceRoute({conversation, attempt}: {conversation: string; attempt: string}) {
  const [artifact, setArtifact] = useState<AgentTraceArtifact | null>();
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const load = async () => {
      try {
        const [first, page] = await Promise.all([
          assistantRequest<ConversationDetail>(`/conversations/${encodeURIComponent(conversation)}`, undefined, controller.signal),
          assistantRequest<ActivityPage>(`/conversations/${encodeURIComponent(conversation)}/activity?attempt=${encodeURIComponent(attempt)}&after=0`, undefined, controller.signal),
        ]);
        if (controller.signal.aborted) return;
        let detail = first;
        let message = detail.messages.find(value => value.attempt_id === attempt);
        const visited = new Set<number>();
        while (!message && detail.next_cursor !== null && !visited.has(detail.next_cursor)) {
          visited.add(detail.next_cursor);
          detail = await assistantRequest<ConversationDetail>(`/conversations/${encodeURIComponent(conversation)}?cursor=${detail.next_cursor}`, undefined, controller.signal);
          message = detail.messages.find(value => value.attempt_id === attempt);
        }
        if (!message) throw new Error("Attempt is not in the retained conversation page.");
        setArtifact(chatTrace(conversation, first.conversation.provider, message, page, new Date().toISOString()));
        setError("");
        if (!page.closed || ["reserved", "starting", "running", "stopping", "reconciling"].includes(message.state))
          timer = setTimeout(load, 2000);
      } catch {
        if (!controller.signal.aborted) setError("Trace unavailable. Check your session and retained conversation, then retry. Any displayed snapshot may be stale.");
      }
    };
    void load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [conversation, attempt, retry]);
  return <main className="h-full overflow-auto bg-background">
    <div className="flex items-center justify-between border-b p-4 text-sm">
      <a href={`/assistant?conversation=${encodeURIComponent(conversation)}`} className="underline underline-offset-4">Back to chat</a>
      <button type="button" className="rounded-md border px-3 py-1 hover:bg-muted" onClick={() => setRetry(value => value + 1)}>Refresh trace</button>
    </div>
    {error && <p role="alert" className="m-4 rounded-md border p-3 text-sm">{error}</p>}
    {artifact ? <AgentTraceViewer artifact={artifact} /> : !error && <p role="status" className="p-8 text-sm text-muted-foreground">{artifact === undefined ? "Loading retained trace…" : "No retained activity is available for this attempt. Capture may be unsupported or disabled."}</p>}
  </main>;
}
