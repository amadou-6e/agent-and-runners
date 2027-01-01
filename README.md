# Agent Anvil Runner

Agent Anvil Runner runs Laomedo's existing chat and provider settings in a
standalone browser app. Use Codex, Claude Code, and OpenCode through Docker, or
use the Docker-free Codex option on a compatible Linux or WSL host.

Start with the [app setup and preview](app/README.md). The build obtains the
original UI and runner files from the pinned public Laomedo revision. The
[Agent Anvil Runner report](docs/agent-anvil-runner.md) records verification and
current limits. [Issue #1](https://github.com/amadou-6e/agent-anvil-runner/issues/1)
tracks the standalone baseline.

For simulated test login backed by real Codex/Claude subscription profiles, see
[hybrid login](docs/hybrid-login.md). It tests account selection and real chat,
not the providers' OAuth screens.

Previously named `agent-and-runners`. Existing state directories, internal native
helper variables, image tags and browser-session keys retain their identifiers
so the rename does not invalidate saved accounts or require another sign-in.

## License

The [MIT License](LICENSE) covers the original Agent Anvil Runner code and
documentation and the selected Laomedo source fetched by the build. Third-party
dependencies and provider tools retain their respective terms. See the [source and
distribution notes](docs/agent-anvil-runner.md#source-and-distribution).
