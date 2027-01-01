import type { ActivityPage, Message } from "../frontend/langflow-skill-viewer/assistant/models";
import { TRACE_SCHEMA, type AgentTraceArtifact } from "./models";

/** Map retained chat activity without inventing provider event counts or execution-end receipts. */
export function chatTrace(conversation: string, provider: string, message: Message & {runner_attempt?: string}, page: ActivityPage, receivedAt: string): AgentTraceArtifact | null {
  if (!page.available || !page.projection) return null;
  return {
    schema_version: TRACE_SCHEMA, captured_at: receivedAt,
    source: {
      application: "agent-anvil-runner", conversation_id: conversation, attempt_id: message.attempt_id,
      ...(message.runner_attempt || message.native_attempt_id ? {runner_attempt_id: message.runner_attempt || message.native_attempt_id!} : {}),
      timing_note: "Invocation start is the chat request receipt. Turn segments use provider timestamps. No execution-end receipt is inferred from capture closure. Event count is unavailable in this chat projection.",
    },
    runs: [{
      run: {
        id: message.attempt_id, node: "assistant", node_label: "Chat response", execution: conversation,
        provider, model: message.model ?? null, started: new Date(message.created_at * 1000).toISOString(),
        ended: null, status: message.state, runner_run_id: message.run_id,
        native_session: page.thread_id ?? null,
        stream_state: !page.closed ? "capturing" : page.complete === true ? "complete" : page.complete === false ? "incomplete" : "unknown",
        reason: page.reason, event_count: null,
      },
      projection: page.projection, truncated: false,
    }],
  };
}
