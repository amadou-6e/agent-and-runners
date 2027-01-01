import { copyFile, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
const require = createRequire(import.meta.url);
const app = require("../package.json");
// Adjacent declarations support relative JS imports as well as package imports.
await writeFile("dist-traces/agent-traces.d.ts", 'export * from "./types/traces/index";\n');
await writeFile("dist-traces/package.json", JSON.stringify({
  name: "@agent-anvil/agent-traces", version: "0.1.0", private: true, type: "module",
  license: "MIT",
  main: "./agent-traces.js", types: "./agent-traces.d.ts",
  exports: {".": {types: "./agent-traces.d.ts", import: "./agent-traces.js"}, "./agent-traces.css": "./agent-traces.css"},
  peerDependencies: {react: "^18.3.1", "react-dom": "^18.3.1"},
  dependencies: {zod: app.dependencies.zod},
}, null, 2) + "\n");
await copyFile("../LICENSE", "dist-traces/LICENSE");
await writeFile("dist-traces/NOTICE.md", "Includes Laomedo activity UI under MIT at revision dddca4771fc246fc4c2452a2c0f5617e3697d138. Third-party dependencies retain their respective licenses. See https://github.com/amadou-6e/agent-anvil-runner for source and build instructions.\n");
