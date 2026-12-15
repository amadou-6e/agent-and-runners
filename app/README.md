# Agent and Runners

One browser chat for the Codex, Claude Code, and OpenCode Docker runners, with a
Docker-free Codex option. The app builds the existing Laomedo chat and provider
settings at `dddca4771fc246fc4c2452a2c0f5617e3697d138` inside its own shell. It owns
local authorization and conversation storage. Docker mode uses the original
provider account service and runner manager. The preparation step downloads only
from the pinned public source archive and stages the selected code locally.

## Build and preview

With Python 3.10+, Node.js 20+, and curl:

```powershell
npm ci --ignore-scripts
python -B prepare_source.py
npm run build
python -B standalone.py --fixture --state .\fixture-preview
```

Open the loopback link printed by the launcher. Use **Settings → Providers →
Add provider → Codex → Continue** to see the device and completion screens.
Fixture sign-in and replies are synthetic.

## Docker

From this directory with Docker running, Git available, and a private state
directory outside the source checkout:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-docker.txt
.\.venv\Scripts\python.exe -B standalone.py --docker --state "$env:LOCALAPPDATA\AgentAndRunners"
```

On Linux use `.venv/bin/python` and a private directory under your home directory.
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
python3 -B standalone.py --state "$HOME/.local/state/agent-and-runners-native"
```

The launcher creates the app's state directory. Create its parent first if it
does not exist. The app checks whether the CLI's sandbox can run and deny a
synthetic file read before enabling provider sign-in and chat. The Codex profile
is app-owned and separate from any existing terminal login. Native mode supports
text chat with shell, apps and plugins disabled.

Provider sign-in and chat require your own account acceptance. Native commands
and Langflow workflow tools are outside this baseline. The source archive can be
supplied offline with `prepare_source.py --archive PATH` when it contains the
exact pinned revision. The generated source, dependencies, and user state stay
outside the published Git tree.
