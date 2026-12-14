# Agent and Runners

Agent and Runners uses one browser chat for every registered backend.
Local Codex is the first adapter. Docker-backed Codex, Claude Code, and
OpenCode are planned for the same interface.

## Run the native chat

Install Python 3.10 or later and the
[Codex CLI](https://developers.openai.com/codex/cli). Make sure `codex` is on
your PATH and sign in using the CLI. From the repository directory, run:

```console
python chat.py --workspace /path/to/your/project
```

Open the loopback URL printed in your terminal. Select a backend, send a
message, and use the same chat for follow-ups. **New chat** starts a fresh
conversation on the selected backend. Stop the local server with Ctrl+C
when finished.

The launcher binds to the local machine and issues a private browser access
link. Keep the link private. The browser transcript stays in this process.
Codex saves native threads in its own history. To continue a known Codex thread
in a new server, pass `--resume CODEX_THREAD_ID` at launch. This restores the
provider context for follow-ups. The browser starts a new transcript.

The native adapter uses the signed-in Codex CLI and its read-only sandbox.
It needs no container, Langflow instance, application account, or separate
database. The selected backend processes your prompts.

The [Agent and Runners report](docs/agent-and-runners.md) records the source
revision, the dependency boundary, and the runner checks completed so far.
Follow [issue #1](https://github.com/amadou-6e/agent-and-runners/issues/1) for the
first standalone build.
