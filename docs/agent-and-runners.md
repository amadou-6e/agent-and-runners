# Agent and Runners

## What belongs here

A Docker runner control plane and a chat app for Codex, Claude Code, and
OpenCode. The baseline should let developers build locally, connect their own
provider accounts, send a message, continue the same conversation, stop a turn,
and reopen retained history. Each provider has its own setup requirements.

Laomedo keeps its workflow authoring, graph execution, app settings, and
deployment integration. The standalone chat needs its own local owner and
conversation storage. Preserve the runner's ownership, invocation identifiers,
authentication, and cancellation behavior at that boundary.

## Source inventory

Inspected [Laomedo develop at dddca4771](https://github.com/amadou-6e/laomedo/tree/dddca4771fc246fc4c2452a2c0f5617e3697d138).

- [Docker registrations](https://github.com/amadou-6e/laomedo/blob/dddca4771fc246fc4c2452a2c0f5617e3697d138/docker/images.json)
  give a concrete allowlist of build context files. There are four registrations
  and 20 unique tracked inputs. The OpenCode worker shares the Codex build
  context with its own image tag. Preserve dependency pins, patches, and third-party notices.
- [Agent and runner owners](https://github.com/amadou-6e/laomedo/tree/dddca4771fc246fc4c2452a2c0f5617e3697d138/src/laomedo)
  provide provider adapters, runner HTTP handling, workspace lifetime, and
  private state. The runner extra uses public
  [py-docker](https://github.com/amadou-6e/py-docker/tree/49652f4281b37e62fb43404532a376a3f1f2e07d).
  Isolate the runner's service start and configuration from the Langflow launcher.
- [Chat frontend](https://github.com/amadou-6e/laomedo/tree/dddca4771fc246fc4c2452a2c0f5617e3697d138/frontend/langflow-skill-viewer/assistant)
  includes the composer, history, messages, and provider selection. It imports
  application auth context, navigation and error components. Provide standalone
  equivalents at those interfaces and serve the frontend with its own API client.
- [Assistant service](https://github.com/amadou-6e/laomedo/tree/dddca4771fc246fc4c2452a2c0f5617e3697d138/src/laomedo/integrations/langflow/assistant)
  currently runs inside Langflow and interfaces with its identity and database
  lifecycle. Extract conversation and turn handling behind a local app owner.
  Keep the graph catalogue, graph permissions, and workflow MCP actions in Laomedo.

The upstream [runner API](https://github.com/amadou-6e/specs/blob/6a4f434fa46ace9ed3306ff8470708c28c583edb/projects/laomedo/subsystems/agent-execution/contract/runner-api.md)
and [application assistant](https://github.com/amadou-6e/specs/blob/6a4f434fa46ace9ed3306ff8470708c28c583edb/projects/laomedo/subsystems/agent-execution/contract/application-assistant.md)
are draft contracts for Laomedo. They identify behavior to check when uncoupling
the app, especially authentication, turn ownership, and uncertain outcomes after
a lost acknowledgement.

## Verification completed

The manifest paths resolve at the pinned revision. Docker 29.10.1 ran the exact
registered version commands against existing local images. Codex and the
OpenCode worker returned `codex-cli 0.159.2`, Claude returned
`2.1.310 (Claude Code)`, and the OpenCode controller returned `1.18.33`.

The containers had no network or host mounts, a read-only root filesystem, and
an ephemeral writable home. The writable home resolved initialization failures
and warnings seen with the first read-only probe. This validates CLI startup on
the available images.

The OpenCode controller also built from a separate source-only context containing
its three manifest-listed inputs. The build ran the image's pinned npm install
and version check. The new image returned `1.18.33` with networking disabled.
Fresh Codex, Claude and OpenCode worker builds, standalone chat, and
authenticated provider turns still need verification.

## First runnable release

1. Confirm the redistribution license for the extracted project-owned files.
   The pinned Laomedo tree has no top-level license. Audit third-party assets,
   notices, and provider dependencies before publishing code, images, or artwork.
2. Package manifest-listed Docker contexts and the runner service entry point.
   Validate clean builds and zero-turn readiness without provider credentials.
   Keep the runner control capability in the host service and outside the browser.
3. Package chat with a local owner, isolated conversation storage, and a
   same-origin API. Test fresh turns, resume, stop, restart, and refusal when
   identity or provider readiness changes using controlled fixtures. Follow
   with one explicit live acceptance run per supported provider.
4. Document consumer setup so a developer can build and run the baseline from
   the public repo using their own provider accounts. Record platform constraints
   and image distribution terms before shipping binaries.

[Tracking issue](https://github.com/amadou-6e/agent-and-runners/issues/1)
