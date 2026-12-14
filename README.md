# Agent and Runners

Agent and Runners is a standalone runner and chat baseline for application
developers. The native terminal chat is the smallest way to try it. The Docker
runner and standalone chat app are tracked in issue #1.

## Run the native chat

Install Python 3.10 or later and the
[Codex CLI](https://developers.openai.com/codex/cli). Make sure `codex` is on
your PATH and sign in using the CLI. From the repository directory, run:

```console
python native_chat.py --workspace /path/to/your/project
```

Send another line to continue the same thread. Use `/exit` to quit or
Ctrl+C to interrupt the local command. To reopen the same thread, pass the ID
printed after the first successful turn:

```console
python native_chat.py --workspace /path/to/your/project --resume THREAD_ID
```

This version uses the signed-in Codex CLI, its read-only sandbox, and its own
thread storage. It needs no container, application account, or separate
database. The selected provider processes your prompts, and Codex retains the
conversation according to its native settings. Claude Code and OpenCode are
planned for the Docker path.

The [Agent and Runners report](docs/agent-and-runners.md) records the source
revision, the dependency boundary, and the runner checks completed so far.
Follow [issue #1](https://github.com/amadou-6e/agent-and-runners/issues/1) for the
first standalone build.
