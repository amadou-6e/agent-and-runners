# Agent and Runners

## What belongs here

Both launch modes share one browser UI. The UI lists the backends registered
with the local chat service and sends each turn through the same endpoint.

- **Native:** The first adapter calls the installed Codex CLI, sends prompts
  over stdin, and resumes an exact native thread. The OS user and the
  provider's sign-in supply identity. Codex stores the thread.
- **Docker:** The planned control plane covers Codex, Claude Code, and OpenCode.
  Register each Docker runner adapter in the same service. Preserve invocation
  identifiers, runner-side authorization, and cancellation across that boundary.

Each adapter receives prompt text and its own opaque conversation reference.
It returns a confirmed reference and reply. The service keeps those references
server-side and keeps each backend's transcript separate. A failed turn keeps
the last confirmed transcript and requires a fresh chat before dispatching again.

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
  Give the extracted runner its own service entry point and configuration.
- [Chat frontend](https://github.com/amadou-6e/laomedo/tree/dddca4771fc246fc4c2452a2c0f5617e3697d138/frontend/langflow-skill-viewer/assistant)
  is the source for the standalone composer, history, messages and account/model
  selection. Reuse its React components and styles. Move host services behind
  standalone adapters.
- [Provider connections](https://github.com/amadou-6e/laomedo/tree/dddca4771fc246fc4c2452a2c0f5617e3697d138/frontend/langflow-skill-viewer/providers)
  supplies the account list, provider picker, sign-in handoffs, and recovery
  screens. Reuse those screens behind the standalone connection API.
- [Assistant service](https://github.com/amadou-6e/laomedo/tree/dddca4771fc246fc4c2452a2c0f5617e3697d138/src/laomedo/integrations/langflow/assistant)
  is a reference for turn handling and recovery. Implement those operations
  against the standalone owner and storage boundary. Laomedo remains the owner
  of workflow and graph features.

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
Fresh Codex, Claude and OpenCode worker builds and Docker chat still need
verification. Six automated tests cover Codex start and exact resume,
loopback authorization, multiple registered backends, and failed turns.
An Edge smoke test switched between two fixture backends in the same UI and
sent a follow-up to the original conversation. The Docker fixture exercised
routing in the initial browser implementation. The source port supersedes
that UI. Live provider and Docker chat verification remain open.

A separate local source port builds the existing React chat and provider
Settings routes without a Langflow installation. It has a local browser
session, conversation store, and app-owned Codex profile. It uses the extracted
Codex device sign-in helper. A controlled browser walkthrough verified the
provider picker, pending and completed sign-in screens, and a chat response.
Native model discovery was checked against the installed Codex app-server.
Live sign-in and provider turns, Claude and OpenCode adapters, and native
commands and activity parity remain open. The extracted UI files are staged
locally pending the reuse license.

The local native turn uses a dedicated Codex profile and a restricted, text-only
configuration. On the tested Windows host, Codex's unelevated sandbox refused
the filesystem read restrictions in a no-turn diagnostic. Live native chat
remains blocked on verifying a supported isolation configuration.

## First runnable release

1. Confirm the redistribution license for the extracted project-owned files.
   The pinned Laomedo tree has no top-level license. Audit third-party assets,
   notices, and provider dependencies before publishing code, images, or artwork.
2. Package manifest-listed Docker contexts and the runner service entry point.
   Validate clean builds and zero-turn readiness without provider credentials.
   Keep the runner control capability in the host service and outside the browser.
3. Connect the Docker adapters to the shared chat. Test fresh turns, resume,
   stop, restart, and refusal when identity or provider readiness changes.
   Follow with one explicit live acceptance run per supported provider.
4. Document consumer setup so a developer can build and run the baseline from
   the public repo using their own provider accounts. Record platform constraints
   and image distribution terms before shipping binaries.

[Tracking issue](https://github.com/amadou-6e/agent-and-runners/issues/1)
