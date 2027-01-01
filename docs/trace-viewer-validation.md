# Agent trace viewer acceptance record

This increment adds agent-run traces only. A job-run artifact (files, logs and
machine-resource samples) is a separate, not-yet-implemented artifact type.

## Stories identified before implementation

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
