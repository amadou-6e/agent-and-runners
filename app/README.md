# Agent and Runners

One browser chat for the Codex, Claude Code, and OpenCode Docker runners, with a
Docker-free Codex option. The app builds the existing Laomedo chat and provider
settings at `dddca4771fc246fc4c2452a2c0f5617e3697d138` inside its own shell. It owns
local authorization and conversation storage. Docker mode uses the original
provider account service and runner manager. The preparation step downloads only
from the pinned public source archive and stages the selected code locally.

## Build and preview

From the repository root, with Python 3.10+, Node.js 20+, and curl on your
PATH:

```sh
cd app
npm ci --ignore-scripts
python -B prepare_source.py
npm run build
python -B standalone.py --fixture --state fixture-preview
```

Use `python3` if that is how your system exposes Python.

Open the loopback link printed by the launcher. Use **Settings → Providers →
Add provider → Codex → Continue** to see the device and completion screens.
Fixture sign-in and replies are synthetic.

## Docker

For the full chat-and-traces workflow, launch the app server below and open its
printed access link at `/assistant` (preserving the URL fragment). `trace.html`
is only the independent file importer. Connect a provider in Settings, send a
message, then use **Inspect trace** below the response. The timeline includes
explicitly captured subagent conversations and their turns.

When embedding the chat in Orbit's integrated browser, add
`--frame-ancestor http://127.0.0.1:EDITOR_PORT --allow-vscode-webview` to the
launch command, using Orbit's retained VS Code server port. Simple Browser's
ancestor chain also includes a VS Code CDN webview. The second option explicitly
admits `https://*.vscode-cdn.net` alongside the exact local origin; pages on that
domain family can therefore frame the app too. It does not grant API access or
relax bearer/Host/write-Origin checks. Both options are opt-in and framing stays
forbidden by default. Do not use the app port as the editor port.

Simple Browser blocks popups. Provider sign-in screens include a selectable,
copyable address: paste it into your browser to finish the provider's own login,
then return here. Claude's completion-code input is available without requiring
a successful popup. No browser sandbox or native permission is changed.

For Codex native subagents set `LAOMEDO_RUNNER_MULTI_AGENT=1`
in the app process environment. `LAOMEDO_RUNNER_OTEL=1` enables the optional
runtime telemetry capture. These flags enable capture/capabilities; they do not
start an agent or create a synthetic chat.

From this directory with Docker running and Git available, install the host
dependencies. They include the protocol package used by Claude Code's local
telemetry receiver.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-docker.txt
```

On Linux:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-docker.txt
install -d -m 700 "$HOME/.local/state/agent-and-runners"
```

For Claude Code, start the independent lease supervisor in a separate terminal
before starting the app. Run it from `app/` and leave it running while using
Claude Code. It supervises cleanup of the exact containers owned by the runner
and uses the `provider-leases` subdirectory of the app's private state directory.

```powershell
$env:PYTHONPATH = (Resolve-Path .\_runner\src).Path
.\.venv\Scripts\python.exe -B -m laomedo.host.leases.service_cli serve --state "$env:LOCALAPPDATA\AgentAndRunners\provider-leases"
```

```sh
PYTHONPATH="$PWD/_runner/src" .venv/bin/python -B -m laomedo.host.leases.service_cli serve \
  --state "$HOME/.local/state/agent-and-runners/provider-leases"
```

Start the app from `app/` in another terminal. If you choose a different state
directory, create it with owner-only access, update both paths, and keep the
supervisor under `provider-leases`.

```powershell
.\.venv\Scripts\python.exe -B standalone.py --docker --state "$env:LOCALAPPDATA\AgentAndRunners"
```

```sh
.venv/bin/python -B standalone.py --docker --state "$HOME/.local/state/agent-and-runners"
```

Open the loopback link printed by the launcher. In **Settings → Providers**,
connect Codex using device sign-in, Claude using the official sign-in page and
completion code, or OpenCode using a Go key. In **Assistant**, pick the saved
connection and model.
The runner builds or resolves the pinned images from the local recipes. The app
keeps runner credentials and the runner HTTP capability out of the browser and
stores conversation history in the selected private state directory.

## Docker-free Codex

On Linux or WSL with the pinned Codex CLI `0.177.4` and Node.js on `PATH`, start
the same app without `--docker`, using a separate private state directory.

```bash
mkdir -p "$HOME/.local/state"
python3 -B standalone.py --state "$HOME/.local/state/agent-and-runners-native"
```

The launcher creates the app's state directory under the existing parent.
The app checks whether the CLI's sandbox can run and deny a
synthetic file read before enabling provider sign-in and chat. The Codex profile
is app-owned and separate from any existing terminal login. Native mode supports
text chat with shell, apps and plugins disabled.

Provider sign-in and chat require your own account acceptance. Native commands
and Langflow workflow tools are outside this baseline. The source archive can be
supplied offline with `prepare_source.py --archive PATH` when it contains the
exact pinned revision. The generated source, dependencies, and user state stay
outside the published Git tree.

## Application entry points

- [shell/main.tsx](shell/main.tsx) wires the standalone navigation, theme, chat,
  and provider settings. Build it after staging the pinned components.
- [standalone.py](standalone.py) owns the local HTTP routes and conversation
  store. The browser uses its same-origin `/api/assistant` and `/api/providers`
  routes through [shell/transport.ts](shell/transport.ts).
- [docker_runner.py](docker_runner.py) adapts those host routes to the three
  Docker controllers. A replacement frontend should send requests through the
  host so account credentials and controller tokens stay server-side.
- [codex_backend.py](codex_backend.py) implements the Docker-free text-chat
  path. [test_docker_mode.py](test_docker_mode.py) shows the host and runner
  interaction with synthetic provider data.


## Windows workspace persistence

On Windows with system long paths disabled, the app keeps atomic receipt and
snapshot staging names short. Workspace hashing, verified copying and owned-tree
cleanup use extended-length paths only for internal filesystem operations; paths
passed to Docker, Git and browser APIs retain their normal form. Link/reparse,
hash, protected-mount and cleanup ownership checks remain enabled.

This addresses the inspected profile's receipt and nested-workspace save failures.
It is not a promise that every upstream component or external tool supports an
arbitrarily deep state directory. A longer profile path or deeply nested selected
skill can still hit a limit in another component; such failures must remain
visible and must not be treated as permission to replay a turn. Native API checks
are separate from the required integrated-browser story tests and owner validation.
