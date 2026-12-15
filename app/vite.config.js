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
    },
  },
  css: { postcss: { plugins: [tailwindcss()] } },
});
