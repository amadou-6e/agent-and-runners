import { test } from "node:test";
import { cp, mkdir, mkdtemp, symlink, writeFile } from "node:fs/promises";
import { execFileSync } from "node:child_process";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";

test("documented relative JS import resolves strict declarations from a separate host", async () => {
  const host = await mkdtemp(join(tmpdir(), "agent-traces-consumer-"));
  await cp("dist-traces", join(host, "viewer"), {recursive: true});
  await mkdir(join(host, "node_modules"));
  // These are the declared peer/type dependencies, not the source app itself.
  for (const name of ["react", "react-dom", "@types", "zod", "csstype"])
    await symlink(resolve("node_modules", name), join(host, "node_modules", name), process.platform === "win32" ? "junction" : "dir");
  await writeFile(join(host, "consumer.ts"), `
import { createElement } from "react";
import { AgentTraceViewer, parseTraceArtifact, mountAgentTrace } from "./viewer/agent-traces.js";
import type { AgentTraceArtifact } from "./viewer/agent-traces.js";
const artifact: AgentTraceArtifact = parseTraceArtifact("{}");
const id: string = artifact.runs[0].run.id;
createElement(AgentTraceViewer, {artifact});
declare const element: HTMLElement;
mountAgentTrace(element, artifact).update(artifact);
// @ts-expect-error parser accepts text, not an unchecked value.
parseTraceArtifact(12);
// @ts-expect-error native run identity is a string, never any.
const invalid: number = artifact.runs[0].run.id;
`);
  await writeFile(join(host, "tsconfig.json"), JSON.stringify({compilerOptions: {
    target: "ES2022", module: "ESNext", moduleResolution: "Bundler", strict: true,
    skipLibCheck: true, noEmit: true,
  }, include: ["consumer.ts"]}));
  execFileSync(process.execPath, [resolve("node_modules/typescript/bin/tsc"), "-p", join(host, "tsconfig.json")], {encoding: "utf8", stdio: "pipe"});
});
