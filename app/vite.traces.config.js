import { mergeConfig } from "vite";
import app from "./vite.config.js";
import { fileURLToPath } from "node:url";

// Reuse the pinned presentation adapters, without bundling chat/session transports.
export default mergeConfig(app, {
  resolve: {alias: {
    // The dependency's default decoder also works during server rendering;
    // its browser export touches document at module load.
    "decode-named-character-reference": fileURLToPath(new URL("./node_modules/decode-named-character-reference/index.js", import.meta.url)),
  }},
  build: {
    outDir: "dist-traces",
    lib: {entry: "traces/index.ts", formats: ["es"], fileName: "agent-traces", cssFileName: "agent-traces"},
    rollupOptions: {
      input: "traces/index.ts",
      external: ["react", "react-dom", "react-dom/client", "react/jsx-runtime"],
    },
  },
});
