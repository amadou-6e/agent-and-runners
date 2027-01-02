import { fileURLToPath } from "node:url";
import tailwindcss from "tailwindcss";
import { defineConfig } from "vite";

const local = relative => fileURLToPath(new URL(relative, import.meta.url));
const source = "./frontend/langflow-skill-viewer/";

// Screens restyled here; the pinned Laomedo files stay as fetched.
const replaced = Object.fromEntries(Object.entries({
  "assistant/conversation/Welcome.tsx": "./shell/rail/Welcome.tsx",
  "assistant/conversation/ConversationTitle.tsx": "./shell/rail/ConversationTitle.tsx",
  "assistant/composer/Composer.tsx": "./shell/rail/Composer.tsx",
  "assistant/history/ConversationHistory.tsx": "./shell/rail/ConversationHistory.tsx",
}).map(([from, to]) => [local(source + from).replaceAll("\\", "/"), local(to)]));
const railScreens = {
  name: "rail-screens", enforce: "pre",
  async resolveId(id, importer, options) {
    const found = await this.resolve(id, importer, {...options, skipSelf: true});
    return found && replaced[found.id.replaceAll("\\", "/")] || null;
  },
};

export default defineConfig({
  esbuild: { jsx: "automatic" },
  plugins: [railScreens],
  resolve: {
    alias: {
      "@/contexts/authContext": local("./shell/auth.ts"),
      "@/components/common/genericIconComponent": local("./shell/Icon.tsx"),
      "@/components/core/codeTabsComponent": local("./shell/Code.tsx"),
      "@/components/ui": local("./shell/ui"),
      "@/components/laomedoProviders": local(source + "providers"),
      "@/components/laomedoErrors": local(source),
      "@/modals/graphAgents": local(source + "agents/activity"),
      "@agent-run-trace/chat": local("./shell/rail/NoChatTrace.tsx"),
      "@agent-run-trace/browser-address": local("./shell/BrowserAddress.tsx"),
    },
  },
  css: { postcss: { plugins: [tailwindcss()] } },
  build: { rollupOptions: { input: { app: local("./index.html"), trace: local("./trace.html") } } },
});
