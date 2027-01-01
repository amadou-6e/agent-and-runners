# Hybrid login verification

## Rename and fresh checks

The repository and app are now named **Agent Anvil Runner** (`agent-anvil-runner`).
The source preparation step restaged all 500 pinned upstream files successfully
after updating provider-screen labels. Existing state directories, helper-variable
names, image tags and session-storage identifiers are preserved for compatibility.

The live HTTP test was rerun for Codex and Claude, including simulated cancel and
failure for each provider before connecting. Both decisions preserved existing
bindings. All six real model requests passed again, including post-restart
follow-ups, and both native credential files remained byte-identical. The 22
non-live checks passed again. Integrated browser control remains unavailable:
Orbit returned an empty browser-tool catalog, and the direct browser tool was
unavailable. The renamed screens have not been visually validated.

## Initial hybrid implementation checks

2027-01-01, Windows, Python 3.12.13, Node 24.24.0. Change tracked by issue #3
and its draft PR; the PR records the tested commit. Native clients: Codex
0.162.0-alpha.17.2 and Claude Code 2.1.358. Existing owner-authorized native
profiles were used for the live checks; these were not newly created test accounts.

| Story / observable outcome | Evidence | Status |
| --- | --- | --- |
| Explicit hybrid launch; normal modes expose no hybrid route | HTTP contract tests and unchanged baseline tests | Backend passed; browser unverified |
| Select only approved aliases; no paths or tokens returned | Strict request/public models; HTTP unauthorized, Origin and extra-field rejection | Backend passed; browser unverified |
| Cancel or simulate failure without changing existing bindings | HTTP tests; no native auth probe on those branches | Backend passed; screens unverified |
| Connect a real subscription and send chat | Authenticated loopback HTTP through real native clients; fresh marker replies from both providers | Live backend passed; browser unverified |
| Follow up with retained context | Correct marker reply from both providers | Live backend passed |
| Restart app, retain binding and history, send another real turn without login | Reopened state, unchanged connection IDs, correct post-restart marker replies from both providers | Live backend passed; browser restart path unverified |
| Disconnect only the app binding | HTTP disconnect removes connections; source credential-file hashes unchanged throughout the live test | Live backend passed; browser unverified |
| Reject unavailable credentials, changed identity/configuration, stale generation and a busy profile | Deterministic service/HTTP contract checks; native status failure fixture | Passed supporting checks; real expiration/recovery unverified |
| Bound a native child that never reads stdin | Real controlled subprocess, large prompt, deadline and confirmed exit | Passed supporting process check |
| Stop, reconnect, retry and failure recovery from the UI | No integrated browser control available | Unverified |

`python -W error::ResourceWarning -m unittest discover -v` passed 22 non-live
tests; the opt-in live test is skipped by default. The separate opt-in live test
passed six real provider requests. The Vite production build passed with existing
dependency directives and bundle-size warnings. `git diff --check` passed.

## Outstanding gates and constraints

Orbit's actual workspace returned `available: false`, `host: web`, and no tools
from `orbit.browserTools`. No substitute browser or native desktop automation was
used. No UI screenshots, actual click paths, responsiveness measurements or owner
acceptance exist for this revision. Browser acceptance and merge remain blocked.

An independent Claude review was attempted through the existing reviewer launcher.
It failed with a native error; the recorded reviewer session transcript could not
be found on this machine. No duplicate review was submitted or approval inferred.
Independent review remains outstanding.

This feature does not test provider OAuth, MFA, consent, refresh-token rotation,
browser cookies, browser-profile restoration, human takeover, Docker credential
transfer, GPU/streaming behavior or a forced process/crash recovery. It consumes
existing native profiles in place. Real expiration/refresh and concurrent native
clients outside the hybrid lease were not exercised. Do not treat cached status
as provider authorization or the test adapter as a production sandbox.
