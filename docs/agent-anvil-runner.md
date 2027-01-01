# Agent Anvil Runner

Agent Anvil Runner extracts Laomedo's chat and provider settings into a standalone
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
- A fresh Windows checkout installed the locked dependencies, fetched and
  verified the pinned source, built the browser UI, and passed all 15 app tests.
  The Docker app started with an empty account store and advertised Codex,
  Claude Code, and OpenCode. The browser displayed the original provider picker
  and OpenCode setup. A Codex browser fixture covered device code screens,
  history after reload, and a follow-up in the same conversation.
- Docker-backed Codex completed device authorization and returned a real reply.
  Reloading the browser restored the conversation, and Codex answered a
  follow-up that depended on the previous reply. A separate live stop check
  showed the runner acknowledge the stop and left the completed replies in
  history. After a clean host restart, the pinned runner refused to resume its
  old native session. The standalone app preserved the transcript and offered
  **Start linked conversation**. An explicitly linked new session returned a
  live reply through a distinct native thread.
- Docker-backed Claude Code completed its official sign-in. With the
  independent lease supervisor and local telemetry receiver ready, the
  shared chat loaded the saved account's models and returned a live reply.
- Docker-backed OpenCode returned a live reply through the same chat using a
  saved Go key with Models-only permissions and a model allowed under the
  workspace privacy policy.
- Automated contract tests exercised each provider through a local runner API
  fixture, including exact resume, stop confirmation, acknowledgement recovery,
  and explicit slash-command admission. No real provider model generated those
  replies.
- The Docker-free Codex option passed in Ubuntu WSL with Codex 0.177.4. The
  sandbox refused a synthetic file read, and the app read the model catalog
  and completed the official device sign-in. The shared chat returned a live
  Codex reply. The chat and provider settings also loaded for an unprivileged
  user without Docker access. On Windows this option runs under WSL.

## Remaining acceptance

Recovery during an in-flight turn remains unverified. Provider command coverage
is limited to the verified paths above. Workflow authoring remains in Laomedo.

The [runner API](https://github.com/amadou-6e/specs/blob/6a4f434fa46ace9ed3306ff8470708c28c583edb/projects/laomedo/subsystems/agent-execution/contract/runner-api.md)
and [application assistant](https://github.com/amadou-6e/specs/blob/6a4f434fa46ace9ed3306ff8470708c28c583edb/projects/laomedo/subsystems/agent-execution/contract/application-assistant.md)
are reference contracts for the original Laomedo behavior. This extraction
does not modify those contracts. [Issue #1](https://github.com/amadou-6e/agent-anvil-runner/issues/1)
tracks the standalone baseline.

## Source and distribution

The [MIT License](../LICENSE) covers the original Agent Anvil Runner code and
documentation and the Laomedo source selected from the pinned revision. The
owner of Laomedo confirmed these terms for the selected source. Keep the
copyright and permission notice when reusing the code.

The build installs dependencies and provider tools under their respective
terms. The current distribution uses local builds and installs. The owner
confirmed the applicable
[Claude Code product terms](https://code.claude.com/docs/en/legal-and-compliance#can-customers-offer-claude-code-in-their-products)
for the current distribution plan. The Docker recipe installs the official
Claude Code binary, and each user connects their own provider account.
