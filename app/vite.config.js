import { fileURLToPath } from "node:url";
import tailwindcss from "tailwindcss";
import { defineConfig } from "vite";

const local = relative => fileURLToPath(new URL(relative, import.meta.url));
const source = "./frontend/langflow-skill-viewer/";

export default defineConfig({
  esbuild: { jsx: "automatic" },
  resolve: {
    alias: {
      "@/contexts/authContext": local("./shell/auth.ts"),
      "@/components/common/genericIconComponent": local("./shell/Icon.tsx"),
      "@/components/core/codeTabsComponent": local("./shell/Code.tsx"),
      "@/components/ui": local("./shell/ui"),
      "@/components/laomedoProviders": local(source + "providers"),
      "@/components/laomedoErrors": local(source),
      "@/modals/graphAgents": local(source + "agents/activity"),
      "@agent-run-trace/chat": local("./traces/ChatTrace.tsx"),
      "@agent-run-trace/browser-address": local("./shell/BrowserAddress.tsx"),
    },
  },
  css: { postcss: { plugins: [tailwindcss()] } },
  build: { rollupOptions: { input: { app: local("./index.html"), trace: local("./trace.html") } } },
});
