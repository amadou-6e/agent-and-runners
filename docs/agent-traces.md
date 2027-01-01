# Agent run traces

The runner chat offers **Inspect trace** below each ordinary agent response.
It is optional and collapsed initially. It uses the retained activity for that
exact conversation/attempt, never starts a run, and reuses the chat's polling.
**Standalone inspector** opens the same attempt at `/traces?conversation=…&attempt=…`.
The app's Traces navigation opens an offline artifact importer.
Standalone live polling stops on a visible load error; use Refresh to retry.

The implementation reuses Laomedo's timeline, explicit conversation hierarchy,
message/tool records, scoped token/cost charts, fuzzy searches and evidence
exports at pinned source revision `dddca4771fc246fc4c2452a2c0f5617e3697d138`.
The graph editor and flow stores are not dependencies of the reusable viewer.

## Standalone page

Build as described in [app setup](../app/README.md). Serve `app/dist` on a local
HTTP server and open `/trace.html`, or use that path on the existing local app.
This page has no chat login or provider dependency. Select a saved trace JSON
file. Imports are bounded to 16 MiB and remain in browser memory; they are not
uploaded, written to local storage, or sent to a provider. Reloading clears them.
An invalid import shows an error and preserves the previous valid view.

**Save trace artifact** saves the entire snapshot, unaffected by current scope or
search. Conversation/telemetry exports retain their donor's scoped/filtered
semantics. Artifacts may contain private messages, tool output and paths; review
before sharing. The chat adapter includes no session capability or provider auth.
It does not attempt to redact arbitrary native payloads.

## Embed in another React app

Run `npm run build:traces` from `app`. Copy the complete `dist-traces` directory.
It contains ES module `agent-traces.js`, `agent-traces.css`, an adjacent declaration
entry and package metadata. React 18 and React DOM 18 are peer runtime
requirements, resolved by the host bundler. Zod 4.6.7 is required to resolve the
exported schema declarations. `npm install /path/to/dist-traces` reads those
requirements; if copying the directory manually, install them in the host too.
Strict TypeScript hosts also need their usual React 18 type packages.
TypeScript consumers use bundler module resolution. This is a local distributable;
it is not published to npm. Keep the repository's MIT/source notices.

```tsx
import { AgentTraceViewer, parseTraceArtifact } from "./agent-traces/agent-traces.js";
import "./agent-traces/agent-traces.css";

const artifact = parseTraceArtifact(savedJson);
return <AgentTraceViewer artifact={artifact} />;
```

For a non-React host, import `mountAgentTrace` and call
`const view = mountAgentTrace(containerElement, parseTraceArtifact(savedJson))`.
`view.update(nextArtifact)` replaces its data; `view.destroy()` unmounts it.
Only the selected container is owned by the viewer. The host still bundles the
React/React DOM peer runtimes; no framework change to the surrounding app is
required. Alternatively serve `trace.html` as an independent local inspector.

`TraceWorkbench` includes the file chooser and recovery UI. `AgentTraceViewer`
is data-only: it has no API, auth, router, polling or agent-dispatch dependency.
Provide a new validated `artifact` snapshot to update it. Scope remains selected
while the invocation IDs stay the same. The host owns authentication, access,
refresh/cancellation and a containing scroll layout. The library stylesheet
includes Tailwind utilities but no global reset or body layout rules; hosts with
their own Tailwind utility namespace should bundle from source or isolate the
viewer. Put a `dark` class on the document root for dark mode, including
portalled popovers. The standalone/app shell follows the system theme.

## Durable contract and Laomedo adapter

The exported Zod schema and TypeScript contract live in
[`app/traces/models.ts`](../app/traces/models.ts). The envelope is:

```ts
{
  schema_version: "agent-anvil.agent-run-trace.v1",
  captured_at: string, // ISO time this snapshot was received, not a render time
  source: {application: string, revision?: string},
  runs: Detail[] // original Laomedo {run, projection, truncated} details
}
```

For a Laomedo host, wrap its already-authorized agent-execution detail responses
in `runs`, preserving their identities, projections, capture status and limit
flags. Set `source.application` to `laomedo` and `source.revision` to the actual
producer revision. The viewer does not fetch another app's endpoints or copy
credentials. Schema parsing rejects another artifact kind/version, malformed
timestamps, duplicate invocation IDs and invalid counters. Unknown projection
extension fields remain available for forward inspection.

The chat adapter maps the message attempt to the invocation ID and the chat
conversation to execution ID. `runner_run_id` and native thread identity stay
separate; `source.runner_attempt_id` retains the runner/native attempt when supplied.
Chat request-receipt time is labelled as such; an execution-end receipt
is not inferred from capture closure. Event count is `null` when the endpoint
does not supply it. `stream_state` reflects evidence completeness independently
from message success. Missing usage/cost remain unknown, including active runs.
The donor's `projection.clock` is a time-source explanation, preserved as text.
Open timeline intervals stop at the envelope's `captured_at` time rather than growing
after a saved file is reopened. Explicit child links are preserved; overlap does
not create inferred subagents. The UI shows capture gaps and truncation.

## Separate job-run artifacts

A simple job-run artifact with files, logs, traces and time-series CPU/memory/GPU
utilization is the next separate feature. No job-run format, scheduler changes
or resource collection is implemented by this increment. Token/cost charts in
agent traces are not machine-resource utilization.

See the [acceptance record](trace-viewer-validation.md) for user stories and
the boundary between automated checks, browser evidence and owner validation.
