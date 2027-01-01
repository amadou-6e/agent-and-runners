import { z } from "zod";
import type { Detail } from "../frontend/langflow-skill-viewer/agents/activity/models";

/** Durable, app-neutral trace envelope. Payloads retain the pinned Laomedo projection. */
export const TRACE_SCHEMA = "agent-anvil.agent-run-trace.v1" as const;
export const MAX_TRACE_BYTES = 16 * 1024 * 1024;
const timestamp = z.string().refine(value => Number.isFinite(Date.parse(value)), "Invalid timestamp");
const id = z.string().min(1).max(2048);
const counters = z.record(z.string(), z.number().finite().nonnegative());
const record = z.record(z.string(), z.unknown());
const cost: z.ZodType<any> = z.lazy(() => z.object({
  amount: z.number().finite().nonnegative().nullable(), currency: z.literal("USD").optional(),
  basis: z.string().optional(), catalog_date: z.string().nullable().optional(), source: z.string().nullable().optional(),
  model: z.string().nullable().optional(), reason: z.string().nullable().optional(),
  per_thread: z.record(z.string(), cost).optional(),
}).passthrough());
const lane = z.object({
  id, thread: id.optional(), turn: id.nullable().optional(), started: timestamp,
  ended: timestamp.nullable(), status: z.string().optional(),
  usage: counters.nullable().optional(), cost: cost.optional(),
  item: record.optional(), conflicting_receipts: z.boolean().optional(),
}).passthrough();
const detail = z.object({
  run: z.object({
    id, node: z.string(), node_label: z.string().nullable().optional(),
    provider: z.string().optional(), execution: z.string().nullable(),
    started: timestamp, ended: timestamp.nullable(), status: z.string(),
    stream_state: z.string(), reason: z.string().nullable().optional(),
    runner_run_id: z.string().nullable(), native_session: z.string().nullable(),
    model: z.string().nullable(), event_count: z.number().int().nonnegative().nullable(),
  }).passthrough(),
  projection: z.object({
    turns: z.array(lane).max(50000), items: z.array(lane).max(50000),
    threads: z.array(z.object({id, parent: z.string().nullable(), title: z.string().optional()}).passthrough()).max(10000),
    usage: counters.nullable(), usage_by_thread: z.record(z.string(), counters.nullable()).optional(),
    usage_points: z.array(z.object({
      at: timestamp, thread: id, turn: id.nullable().optional(),
      usage: counters, cost, turn_usage: counters.nullable().optional(), turn_cost: cost.optional(),
    }).passthrough()).max(50000),
    clock: z.string(), cost, cost_reason: z.string(),
    telemetry: z.array(record).max(50000), telemetry_coverage: z.string(),
    diagnostics: z.array(record).optional(),
  }).passthrough(),
  truncated: z.boolean(),
}).passthrough();
export const traceArtifactSchema = z.object({
  schema_version: z.literal(TRACE_SCHEMA), captured_at: timestamp,
  source: z.object({
    application: z.string().min(1), revision: z.string().optional(),
    conversation_id: z.string().optional(), attempt_id: z.string().optional(),
    runner_attempt_id: z.string().optional(),
    timing_note: z.string().optional(),
  }).strict(),
  runs: z.array(detail).max(64),
}).strict().superRefine((artifact, context) => {
  const ids = artifact.runs.map(value => value.run.id);
  if (new Set(ids).size !== ids.length)
    context.addIssue({code: "custom", message: "Duplicate invocation IDs"});
});

export type AgentTraceArtifact = {
  schema_version: typeof TRACE_SCHEMA;
  captured_at: string;
  source: z.infer<typeof traceArtifactSchema>["source"];
  runs: Detail[];
};

/** Validate untrusted files before they reach the donor presentation components. */
export function parseTraceArtifact(text: string): AgentTraceArtifact {
  if (new TextEncoder().encode(text).byteLength > MAX_TRACE_BYTES)
    throw new Error("Trace exceeds the 16 MiB import limit.");
  let value: unknown;
  try { value = JSON.parse(text); }
  catch { throw new Error("This file is not valid JSON. Choose an agent trace artifact."); }
  const parsed = traceArtifactSchema.safeParse(value);
  if (!parsed.success)
    throw new Error("Unsupported or invalid agent trace. Expected agent-anvil.agent-run-trace.v1 with valid run projections.");
  return parsed.data as AgentTraceArtifact;
}
