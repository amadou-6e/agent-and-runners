# Agent and Runners

Agent and Runners extracts Laomedo's chat and provider settings into a standalone
browser app. Codex, Claude Code, and OpenCode share the chat and use their
existing Docker runners. A Docker-free Codex option uses the same UI with the
installed CLI on Linux or WSL. See the [app setup](../app/README.md).

## Source and runtime boundaries

- [Laomedo develop `dddca4771`](https://github.com/amadou-6e/laomedo/tree/dddca4771fc246fc4c2452a2c0f5617e3697d138)
  supplies the chat components, sign-in screens, runner recipes and provider
  services. Preparation selects and verifies the source at this revision before
  writing files. The app repository contains the standalone shell, adapters,
  and extraction instructions. Generated upstream files stay local.
- The standalone app binds to loopback and uses its own browser capability and
  private conversation store. It relies on no Langflow install, components,
  authentication, migrations or database lifecycle.
- Docker mode reuses Laomedo's saved-account service and isolated controller
  manager. The host enforces account generation and keeps runner capabilities
  and native credentials private. The app submits a new turn once and can look up an uncertain
  acknowledgement by identity. Follow-ups bind the last observed run, native
  thread and workspace snapshot. Stop requests are distinct from confirmed
  stop. Activity and available native commands come from the owned runner.
- Docker-free mode uses an isolated Codex profile and checks the CLI's actual
  filesystem sandbox before it allows sign-in or text chat. Its shell, apps,
  plugins and web search are disabled. Windows users can use the WSL mode on
  a compatible WSL install or the Docker mode.

## Verification

- From the pinned [image manifest](https://github.com/amadou-6e/laomedo/blob/dddca4771fc246fc4c2452a2c0f5617e3697d138/docker/images.json),
  all three unique Docker contexts built with only the declared files and
  Docker's build cache. Codex, Claude, OpenCode, and the OpenCode worker passed
  the registry version checks with no network or credentials at runtime. The
  app uses its own image tags and image-build state, independently of Laomedo.
- The standalone Docker app started using a fresh Python environment and an
  empty account store. The browser displayed the original three-provider picker
  and OpenCode setup. A Codex browser fixture exercised its device code screens,
  the first reply, history after reload, and a follow-up in the same conversation.
- Docker-backed Codex completed device authorization and returned a real reply.
  Reloading the browser restored the conversation, and Codex answered a
  follow-up that depended on the previous reply. A separate live stop check
  showed the runner acknowledge the stop and left the completed replies in
  history.
- Docker-backed Claude reached its official sign-in handoff. OpenCode saved,
  deduplicated and removed a synthetic Go key through the local account service.
  The Claude account completion and live model replies for Claude and OpenCode
  are still pending.
- Automated contract tests exercised each provider through a local runner API
  fixture, including exact resume, stop confirmation, acknowledgement recovery,
  and explicit slash-command admission. No real provider model generated those
  replies.
- The Docker-free Codex option passed in Ubuntu WSL with Codex 0.177.4. The
  sandbox refused a synthetic file read, and the app read the model catalog
  and reached the official device sign-in handoff without connecting an
  account. On Windows this option runs under WSL.

## Remaining acceptance

Live Claude and OpenCode chat, a Docker-free Codex reply, and broader recovery
with live containers remain open. Provider command coverage is limited to the
verified paths above. Workflow authoring remains in Laomedo.

The [runner API](https://github.com/amadou-6e/specs/blob/1de8cc406f794b9c728850101e8cf02a26692f10/projects/laomedo/subsystems/agent-execution/contract/runner-api.md)
and [application assistant](https://github.com/amadou-6e/specs/blob/1de8cc406f794b9c728850101e8cf02a26692f10/projects/laomedo/subsystems/agent-execution/contract/application-assistant.md)
are reference contracts for the original Laomedo behavior. This extraction
does not modify those contracts. [Issue #1](https://github.com/amadou-6e/agent-and-runners/issues/1)
tracks the standalone baseline.

## Source and distribution

The original code and documentation in Agent and Runners are available under
the [MIT License](../LICENSE). The build fetches the pinned Laomedo code and
installs provider tools locally. Those components keep their own terms.

Permission to redistribute the pinned Laomedo sources and bundled runner
images remains a separate release decision. The owner confirmed the applicable
[Claude Code product terms](https://code.claude.com/docs/en/legal-and-compliance#can-customers-offer-claude-code-in-their-products)
for the current distribution plan. The Docker recipe installs the official
Claude Code binary, and each user connects their own provider account.
