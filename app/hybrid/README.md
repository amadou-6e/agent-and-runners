# Hybrid login test adapter

This package simulates account selection and consent, then delegates chat to the
official native Codex or Claude Code executable using an approved external profile.
It does not intercept OAuth, produce provider tokens, or verify a fresh login.

- `models.py`: strict private profile configuration, public alias projections and
  app-local binding contracts; field descriptions distinguish identity from auth.
- `settings.py`: explicit-file Pydantic settings and fixed execution bounds.
- `service.py`: simulated consent, identity/configuration pins, binding storage and
  app-local disconnect. External credentials are not copied or deleted.
- `native.py`: native login status, per-profile hybrid leases and bounded real turns.

`HybridLogin.connect({"profile_id": "codex-test", "outcome": "connect"})` checks
native subscription status and saves a metadata-only binding. Outcomes `cancel`
and `fail` simulate UI decisions without touching bindings or native credentials.
`run(connection, message, history, on_start)` checks the identity again and makes
one real request; `on_start` exposes only the owned child handle to Stop.
`close()` kills owned children, waits for exit, and releases app state custody.

See [setup and acceptance](../../docs/hybrid-login.md) before enabling this mode.
