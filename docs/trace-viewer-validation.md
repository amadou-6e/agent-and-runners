# Agent trace viewer acceptance record

This increment adds agent-run traces only. A job-run artifact (files, logs and
machine-resource samples) is a separate, not-yet-implemented artifact type.

## Stories identified before implementation

Inspection follow-up: launch the real Assistant app in Orbit, connect a real
provider, send a chat turn, open its trace and navigate explicitly captured child
conversations/turns. The standalone importer alone does not satisfy this story.
For embedding, admit the explicitly configured loopback editor origin and, only
with the separate VS Code opt-in, its HTTPS `*.vscode-cdn.net` webview ancestors.
Default framing stays refused; arbitrary remote/wildcard origins are rejected,
and bearer authentication and same-origin write checks remain mandatory. The
provider screens need a selectable/copyable sign-in address and an available
Claude code input when popups are blocked. Real browser
loading, login, live parent/child traces and expired-session recovery still need
interactive evidence.

| Story | Observable acceptance criteria | Failure and recovery |
| --- | --- | --- |
| Inspect a chat attempt | Explicit Inspect trace opens retained activity for exactly that conversation and attempt; hiding leaves chat intact; opening makes no POST/agent call | Missing capture explains that evidence is unavailable; retry is read-only; failed refresh does not relabel an old snapshot as current |
| Inspect a saved agent trace | Standalone page imports a versioned artifact and shows invocation/thread/turn timeline, messages/tools, usage/cost and runtime records | Wrong version/type, malformed JSON, oversized files and invalid structure are rejected; previous valid artifact remains available |
| Explore evidence | Selecting an invocation, explicit child conversation or turn scopes the same evidence; All activity restores scope; fuzzy search and JSON/Markdown exports retain identity and capture status | Empty selections and missing usage stay unknown; no children or token counts are invented |
| Save and reopen | Exported full artifact reimports with source, capture time, run IDs and projections preserved, including partial capture | Sensitive content warning is adjacent to export; app credentials are never included by the adapter |
| Embed elsewhere | Separate library exports a React viewer/parser/contracts; standalone HTML works without chat auth or provider connections | Viewer has no transport, model dispatch or app-session dependency; host owns data access and updates |
| Observe live activity | Existing chat polling supplies updates while expanded, without a second poller or run launch | Cancellation/unmount stops adapter fetches; unavailable/expired auth has visible retry; unknown capture and execution status remain separate |

## Scope and evidence

The viewer is not a browser-session manager or remote-control stream. Browser
profile restoration, takeover, concurrent profile use and stream FPS/GPU criteria
are unsupported here, rather than claimed tested capabilities. Existing app
authentication must remain unchanged; authenticated chat/expired-session recovery
still require real-browser verification.

Integrated browser discovery in the running Orbit embedded host on 2027-01-01
returned `available: false`, `host: web`, `tools: []`. Simple Browser can display a
preview but supplies no direct inspection tools. No external browser substitution
is assumed. Automated checks and builds will be recorded separately from real
workflow results. Final owner inspection and validation are required before merge.

## Checked source and results

Source revision `ab1406835241dfa303fc391cf25bfe3348f04bda`, Windows, Node
24.22.1, Python 3.12 from the existing Orbit venv, React 18.3.1 and Vite 6.4.6.
No provider credentials were copied and no model-backed runner job was launched.

| Check | Result and boundary |
| --- | --- |
| Pinned-source generation | All 500 selected files staged successfully with the archive digest and original-file SHA256 guards |
| App build, library build and declarations | Pass; Vite reports upstream module-directive/comment warnings and a large shared chunk. Runtime performance has not been measured |
| Trace checks | 13 pass, covering schema failures, identity/capture preservation, unknown values, open intervals, actual pinned-projector outputs, SSR and independent strict TypeScript consumption |
| Backend regression checks | 15 existing tests pass; plain system Python lacked Pydantic, so the existing Orbit venv supplied the dependencies |
| Distribution contents | Confirmed JS, CSS, adjacent declaration entry, `types/`, package metadata, MIT license and source notice after the completed build |
| Claude source review | Initial review of `c0f46d95` requested one P1 and three P2 corrections. Focused recheck at `ab140683` approved source: all four closed, no new P0/P1/P2. This was static review, not independent test execution |
| Integrated preview | VS Code fetched `trace.html` and its built assets successfully at 11:49 local time on 2027-01-01. The command timed out; no current screenshot or interactive workflow evidence was obtained. This was an earlier build, not final visual validation |

The projector inputs are explicitly synthetic unit receipts processed by the
real pinned projectors. They establish wire compatibility, not live provider
capture or UI acceptance. The initial reviewer request failed with native
ECONNRESET/ECONNREFUSED and no verdict; the transcript was inspected before the
unfinished attempt was explicitly abandoned. The same reviewer session then
completed the substantive review and recheck.

## Story-by-story outstanding evidence

All six browser stories above remain **unverified in the real interactive
workflow**. Parser, projection and type tests support them but do not replace
clicking, scope/search interactions, actual downloads/reimports, provider traces,
expired-session recovery or light/dark plain-host inspection. Claude's visual
verdict is **INCOMPLETE**. Owner validation has not occurred; the PR is a draft
and no UI merge is authorized by these results.

Standalone live polling stops after a visible load error and offers manual
Refresh; it does not promise automatic recovery. Other nonblocking source-review
observations remain: an explicit null `diagnostics` value is not admitted (the
three current projectors emit arrays); after a successful manual trace refresh,
later background poll warnings can remain hidden until the next successful
page, although the displayed snapshot time stays accurate. Separate-consumer
test directories are retained for diagnosis rather than automatically removed.


## Full chat entry point and embedding follow-up

Reviewed source `a0b7d831ff266636270ee9fc55609b8223c01fc5` adds explicit
loopback-editor framing and a separate VS Code CDN webview opt-in. The installed
Orbit profile confirms that nested webview origin. Default framing remains denied;
bearer authentication, Host validation and write-Origin checks remain unchanged.
Provider screens expose selectable/copyable authorization addresses, including a
manual fallback when clipboard access fails. Claude code entry no longer depends
on a popup opening. The wider CDN frame family requires explicit launch flags.

The actual Docker-backed Assistant is running at local port 6174, `/assistant`,
with native multi-agent and telemetry flags enabled. Its state and access logs
are outside Git in an owner-restricted profile. No ambient credentials were
copied, no provider account was connected and no model-backed turn was launched
by the agent. The authenticated current access link was passed privately to
Orbit's `orbit.openBrowser`; the command returned `opened: true`. HTTP checks
confirm non-fixture mode and Codex/Claude/OpenCode support. These are dispatch
and server checks, not proof of rendered or authenticated interaction. The old
port-6173 importer remains available only as a separate artifact viewer.

Pinned source generation (500 files), the app production build, 18 Python tests
and 14 Node tests pass. Claude's focused recheck approved source a0b7d831:
embedding P1, popup P2 and IPv6 P3 closed, with no new P0/P1/P2. Its visual verdict
remains INCOMPLETE. Optional wording on the OpenCode key-console address still
mentions sign-in; provider integration needs actual browser coverage.

The normal folder's direct browser-tool command requires Workspace Trust, and
browser-connect is restricted to extension-development workspaces. Neither
restriction was bypassed; screenshot capture yielded no fresh evidence. Actual
rendering, owner provider connection, parent/child turns, expiry/retry and the
other stories above remain unverified. Owner confirmation is pending. No UI
merge is authorized by source review or these automated results.
