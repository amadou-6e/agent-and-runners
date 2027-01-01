# Agent and Runners

Agent and Runners runs Laomedo's existing chat and provider settings in a
standalone browser app. Use Codex, Claude Code, and OpenCode through Docker, or
use the Docker-free Codex option on a compatible Linux or WSL host.

Start with the [app setup and preview](app/README.md). The build obtains the
original UI and runner files from the pinned public Laomedo revision. The
[Agent and Runners report](docs/agent-and-runners.md) records verification and
current limits. [Issue #1](https://github.com/amadou-6e/agent-and-runners/issues/1)
tracks the standalone baseline.

For simulated test login backed by real Codex/Claude subscription profiles, see
[hybrid login](docs/hybrid-login.md). It tests account selection and real chat,
not the providers' OAuth screens.

## License

The [MIT License](LICENSE) covers the original Agent and Runners code and
documentation and the selected Laomedo source fetched by the build. Third-party
dependencies and provider tools retain their respective terms. See the [source and
distribution notes](docs/agent-and-runners.md#source-and-distribution).
