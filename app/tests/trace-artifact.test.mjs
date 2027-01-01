import assert from "node:assert/strict";
import { test } from "node:test";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { readFile } from "node:fs/promises";
import { execFileSync } from "node:child_process";
import { AgentTraceViewer, parseTraceArtifact, TRACE_SCHEMA, traceFromChatActivity } from "../dist-traces/agent-traces.js";

// Synthetic unit inputs only; these are not provider/UI acceptance evidence.
const at = "2027-01-01T10:00:00Z";
const cost = {amount: null, currency: "USD", basis: "unknown", catalog_date: "", source: null};
const projection = () => ({turns: [], items: [], threads: [], usage: null, usage_points: [], clock: "runner receipt time", cost, cost_reason: "Not captured.", telemetry: [], telemetry_coverage: "Not configured"});
const artifact = () => ({schema_version: TRACE_SCHEMA, captured_at: at, source: {application: "unit-test"}, runs: [{
  run: {id: "attempt-1", node: "assistant", execution: "conversation-1", started: at, ended: null, status: "failed", stream_state: "incomplete", runner_run_id: null, native_session: null, model: null, event_count: null},
  projection: projection(), truncated: false,
}]});
const parse = value => parseTraceArtifact(JSON.stringify(value));

test("versioned artifact round-trips retained evidence, unknown values and extensions", () => {
  const value = artifact();
  value.runs[0].projection.items.push({id: "tool-1", thread: "native-thread", started: at, ended: null, item: {type: "commandExecution", command: "echo hello", output: "retained output"}, conflicting_receipts: true});
  value.runs[0].projection.diagnostics = [{code: "capture_gap", sequence: 12}];
  value.runs[0].run.provider_receipt = {id: "native-run-1"};
  assert.deepEqual(parse(value), value);
});

test("job artifacts, wrong versions, malformed JSON and invalid timestamps fail", () => {
  assert.throws(() => parseTraceArtifact("{"), /valid JSON/);
  assert.throws(() => parse({...artifact(), schema_version: "job-run.v1"}), /Unsupported/);
  const invalid = artifact(); invalid.runs[0].run.started = "not-a-date";
  assert.throws(() => parse(invalid), /Unsupported/);
  invalid.runs[0].run.started = at; invalid.runs[0].projection.turns = null;
  assert.throws(() => parse(invalid), /Unsupported/);
});

test("duplicate invocation identities, negative counters and oversized input fail", () => {
  const duplicate = artifact(); duplicate.runs.push(duplicate.runs[0]);
  assert.throws(() => parse(duplicate), /Unsupported/);
  const invalid = artifact(); invalid.runs[0].projection.usage = {inputTokens: -1};
  assert.throws(() => parse(invalid), /Unsupported/);
  assert.throws(() => parseTraceArtifact(" ".repeat(16 * 1024 * 1024 + 1)), /16 MiB/);
});

test("source contract does not accept app bearer tokens", () => {
  const invalid = artifact(); invalid.source.token = "must-not-export";
  assert.throws(() => parse(invalid), /Unsupported/);
});

test("chat adapter preserves exact attempt, native identity and capture status without fabricating counts/end", () => {
  const message = {attempt_id: "attempt-a", run_id: "runner-a", runner_attempt: "native-attempt-a", state: "completed", created_at: 1798797600, model: "reported-model"};
  const page = {available: true, projection: projection(), closed: true, complete: false, thread_id: "native-a", reason: "capture_gap"};
  const value = traceFromChatActivity("conversation-a", "codex", message, page, at);
  assert.equal(value.source.attempt_id, "attempt-a");
  assert.equal(value.source.runner_attempt_id, "native-attempt-a");
  assert.equal(value.runs[0].run.native_session, "native-a");
  assert.equal(value.runs[0].run.stream_state, "incomplete");
  assert.equal(value.runs[0].run.status, "completed");
  assert.equal(value.runs[0].run.event_count, null);
  assert.equal(value.runs[0].run.ended, null);
  assert.deepEqual(parse(value), value);
  assert.equal(traceFromChatActivity("c", "codex", message, {...page, available: false}, at), null);
});

test("server render keeps missing usage unknown, no invented zero totals", () => {
  const html = renderToStaticMarkup(createElement(AgentTraceViewer, {artifact: parse(artifact())}));
  assert.match(html, /Unknown/);
  assert.match(html, /incomplete/);
  assert.match(html, /not whether the task succeeded/);
  assert.match(html, /No timestamped usage captured/);
  assert.doesNotMatch(html, /NaN|Infinity|Invalid Date/);
});

test("multiple viewers use unique conversation heading identities", () => {
  const html = renderToStaticMarkup(createElement("div", null,
    createElement(AgentTraceViewer, {artifact: parse(artifact())}),
    createElement(AgentTraceViewer, {artifact: parse(artifact())})));
  const ids = [...html.matchAll(/<h2 id="([^"]+)"/g)].map(value => value[1]);
  assert.equal(new Set(ids).size, ids.length);
});

test("empty artifact is inspectable without invalid timeline bounds", () => {
  const value = artifact(); value.runs = [];
  const html = renderToStaticMarkup(createElement(AgentTraceViewer, {artifact: parse(value)}));
  assert.match(html, /No captured agent invocations/);
  assert.doesNotMatch(html, /NaN|Infinity|Invalid Date/);
});

test("embeddable library has no app authentication or dispatch transport", async () => {
  const module = await readFile(new URL("../dist-traces/agent-traces.js", import.meta.url), "utf8");
  assert.doesNotMatch(module, /api\/assistant|sessionStorage|Authorization|fetch\(/);
});

test("offline open turn durations are bounded by their capture clock", () => {
  const value = artifact();
  value.runs[0].run.native_session = "native-thread";
  value.captured_at = "2027-01-01T10:00:10Z";
  value.runs[0].projection.threads = [{id: "native-thread", parent: null}];
  value.runs[0].projection.turns = [{id: "turn-1", thread: "native-thread", started: at, ended: null, status: "running"}];
  const html = renderToStaticMarkup(createElement(AgentTraceViewer, {artifact: parse(value)}));
  assert.match(html, /10\.0s/);
  assert.equal(value.runs[0].projection.turns[0].ended, null);
});

test("actual pinned Codex, Claude and OpenCode projectors round-trip without normalizing unknowns", () => {
  const projections = JSON.parse(execFileSync(process.env.TRACE_PROJECTOR_PYTHON || "python", ["-B", "tests/project-donor.py"], {encoding: "utf8"}));
  for (const [provider, projection] of Object.entries(projections)) {
    const value = artifact(); value.captured_at = "2027-01-01T10:00:10Z";
    value.runs[0].projection = projection; value.runs[0].run.provider = provider;
    const parsed = parse(value);
    assert.deepEqual(parsed, value, provider);
    const html = renderToStaticMarkup(createElement(AgentTraceViewer, {artifact: parsed}));
    assert.doesNotMatch(html, /NaNs|Infinity|Invalid Date/, provider);
  }
  assert.equal(projections.claude.cost.catalog_date, null);
  assert.deepEqual(projections.opencode.turns[0].cost, {amount: null});
  assert.ok(projections.opencode.items.some(item => item.turn === null));
  assert.ok(projections.opencode_orphan.usage_points.some(point => point.turn === null));
});

test("chat capture time is supplied by receipt, independent of message rerenders", () => {
  const message = {attempt_id: "a", run_id: null, state: "running", created_at: 1798797600};
  const page = {available: true, projection: projection(), closed: false, complete: null, reason: null};
  assert.equal(traceFromChatActivity("c", "codex", {...message}, page, at).captured_at, at);
  assert.equal(traceFromChatActivity("c", "codex", {...message}, page, at).captured_at, at);
});
