# Hybrid login: simulated consent, real native chat

Use this only to test app account selection and downstream chat with a previously
authenticated test account. It is not a production login mechanism, provider
login simulator, credential importer or OAuth test. The browser always displays
a test-mode banner; provider requests consume real subscription allowance.

## Setup

Prepare/build the app as in [the app README](../app/README.md). Install Python
dependencies from `app/requirements-hybrid.txt` into its virtual environment.
The prepared upstream private-state helper provides OS-specific state protection.
No Docker, WSL or native filesystem-sandbox probe is used in this test mode.

Sign into each dedicated test profile with the official CLI beforehand. The native
executables must support the flags in `app/hybrid/native.py`. Windows validation
uses Codex `0.162.0-alpha.17.2` and Claude Code `2.1.358`; other versions need a
compatibility check. Configure native executables rather than npm `.cmd` wrappers.

Write a private operator config outside Git, for example
`%LOCALAPPDATA%/AgentAnvilRunnerHybrid/profiles.json`. This file is trusted executable
configuration: the app never accepts these locations or model IDs from a browser.
Replace every location and select account-supported models in this example:

```json
{
  "lease_directory": "C:/Users/YOUR_USER/AppData/Local/AgentAnvilRunnerHybrid/leases",
  "timeout_seconds": 90,
  "profiles": [
    {
      "id": "codex-test",
      "label": "Codex test account",
      "provider": "codex",
      "directory": "C:/Users/YOUR_USER/.codex-test",
      "executable": "C:/absolute/path/to/codex.exe",
      "model": "YOUR_ACCOUNT_SUPPORTED_CODEX_MODEL",
      "effort": "medium"
    },
    {
      "id": "claude-test",
      "label": "Claude test account",
      "provider": "claude",
      "directory": "C:/Users/YOUR_USER/.claude-test",
      "executable": "C:/absolute/path/to/claude.exe",
      "model": "sonnet",
      "effort": "medium"
    }
  ]
}
```

Use the same lease directory for all hybrid instances that share profiles.
Profile directories, app state and leases must be outside Git. State must neither
contain a native profile nor be inside one. Do not copy tokens into this config.
The adapter currently requires native file-backed credentials; keyring-only Codex
profiles are unsupported. Configure that through the official client separately.

From the repository root, on Windows:

```powershell
python -m venv app/.venv
app/.venv/Scripts/python.exe -m pip install -r app/requirements-hybrid.txt
app/.venv/Scripts/python.exe -B app/standalone.py `
  --hybrid-login-config "$env:LOCALAPPDATA/AgentAnvilRunnerHybrid/profiles.json" `
  --state "$env:LOCALAPPDATA/AgentAnvilRunnerHybrid/app-state"
```

The launcher's loopback access link opens the normal app. In Orbit, open it in
the workspace's integrated browser. Never publish or commit that capability link.
The explicit flag is mutually exclusive with `--fixture` and `--docker`; state is
marked `hybrid` so it cannot silently become normal/native state on a later launch.

## User experience and expected outcomes

1. Open Settings → Providers. Only configured aliases and labels appear; paths,
   executable locations, provider email addresses and tokens are not returned.
2. Select an alias. The consent panel says it is simulated and that chat is real.
   Cancel and Simulate login failure leave existing bindings unchanged.
3. Connect test account. A native cached-login check verifies the subscription
   mechanism and pins account identity metadata to this app's binding. It does
   not prove the provider will accept a later model request.
4. Open Assistant, select the connected account/model, and send a message. The
   native profile is rechecked and the request uses the real provider. There is
   no synthetic reply or API-key fallback. Follow-ups replay up to eight completed
   app exchanges; this does not implement native thread resume or runner commands.
5. Restart the app with the same config/state. The binding and transcript persist;
   the next turn rechecks native identity. Restart with a fresh app-state directory:
   the external profile remains signed in, but this new app needs simulated consent.
6. Disconnect test binding. Only this app's metadata changes; the external account
   stays signed in. Old conversation generations are refused after a rebind.

## Failure, isolation and recovery

Normal modes expose no hybrid route or control. Every hybrid route uses the
existing loopback capability, Host and mutation-Origin checks. Unknown aliases,
extra request fields, absent credentials, a non-subscription login, changed
identity/configuration and stale generations fail closed. Repair the native test
profile or explicitly reconnect the fixture; the app never launches sign-in.

Hybrid instances serialize use of a profile through an OS-backed file lock. A
busy profile is refused rather than queued. This does not lock out unrelated
native clients that do not participate. Use dedicated profiles and do not switch
their accounts or edit their credentials during a turn. Native token refresh is
left to the official client; the adapter never restores old token snapshots.

Each turn has a monotonic 10–180 second bound (90 by default), a 1 MiB output
limit and a fresh temporary working directory. Stop terminates the owned client;
cleanup confirms local exit. It cannot guarantee that already submitted provider
work stopped or was not billed. Interrupted turns are not automatically replayed.

Shell, web, apps/plugins and built-in tools are disabled using each native CLI's
supported controls. This hybrid host mode does not provide the production Docker
boundary or prove filesystem read isolation. Treat fixture prompts and the local
machine as trusted; aliases and profile folders are not an OS security boundary.

## Verification gates

Check both providers' real replies, follow-ups, no-login reuse after app restart,
disconnect without native logout, malformed/unknown selection, failed native auth,
identity/config drift, busy profiles, cancellation and closed/disabled mode.
Keep unit/HTTP checks distinct from real provider calls. Set
`HYBRID_LIVE_CONFIG` to an operator config to opt into model-backed integration
tests; ordinary tests must never consume real account allowance.

Actual integrated-browser success, cancellation/failure screens, reconnect and
restart paths need separate user-story evidence and owner validation before merge.
If the integrated browser tools are unavailable, those paths remain unverified.

Run the backend checks from `app/`:

```powershell
.venv/Scripts/python.exe -m unittest discover -v
$env:HYBRID_LIVE_CONFIG = "$env:LOCALAPPDATA/AgentAnvilRunnerHybrid/profiles.json"
.venv/Scripts/python.exe -m unittest test_hybrid.HybridLiveTests -v
```

The second command makes six real requests when both providers are configured:
an initial message, follow-up, and post-restart follow-up for each provider.
See the [verification record](hybrid-login-verification.md) for tested boundaries
and outstanding browser acceptance.
