import { createRoot } from "react-dom/client";
import { useEffect, useState } from "react";
import { BrowserRouter, Link, NavLink, Navigate, Route, Routes } from "react-router-dom";
import { ChevronLeft, Github, MessageSquare, Settings, Terminal, Workflow } from "lucide-react";
import AssistantPage from "../frontend/langflow-skill-viewer/assistant/AssistantPage";
import ProviderConnections from "../frontend/langflow-skill-viewer/providers/ProviderConnections";
import { AuthContext } from "./auth";
import { localFetch } from "./transport";
import HybridLogin from "./HybridLogin";
import "@fontsource-variable/inter/standard.css";
import "@fontsource-variable/jetbrains-mono";
import "./theme.css";

const headerAction = "flex h-8 items-center gap-2 rounded-md text-sm text-muted-foreground hover:bg-accent hover:text-primary";

function AppHeader({ fixture }: { fixture: boolean }) {
  return (
    <header className="flex h-12 shrink-0 items-center justify-between border-b bg-background pl-2.5 pr-2">
      <Link to="/assistant" className={`${headerAction} w-8 justify-center`} aria-label="Agent Anvil Runner home" title="Agent Anvil Runner">
        <Workflow size={20} aria-hidden="true" />
      </Link>
      <nav className="flex items-center gap-3" aria-label="App">
        {fixture && <span className="text-xs text-muted-foreground">Fixture preview</span>}
        <NavLink to="/assistant" className={`${headerAction} px-2`}>
          <MessageSquare size={16} aria-hidden="true" /> Assistant
        </NavLink>
        <a href="https://github.com/amadou-6e/agent-anvil-runner" className={`${headerAction} px-2`} target="_blank" rel="noreferrer" aria-label="GitHub repository" title="GitHub repository">
          <Github size={16} aria-hidden="true" />
        </a>
        <span className="h-7 w-px bg-border" aria-hidden="true" />
        <NavLink to="/settings/providers" className={`${headerAction} px-2`} aria-label="Settings" title="Settings">
          <Settings size={16} aria-hidden="true" />
        </NavLink>
      </nav>
    </header>
  );
}

function ProviderSettings({ providers, hybrid }: { providers: string[]; hybrid: boolean }) {
  return (
    <div className="flex h-full flex-col overflow-auto overflow-x-hidden bg-background">
      <div className="mx-auto flex w-full max-w-[1440px] flex-1 flex-col">
        <div className="px-6 pb-6 pt-10" aria-labelledby="settings-heading" role="region">
          <div className="flex items-center gap-2">
            <Link to="/assistant" aria-label="Go back" className="flex size-6 items-center justify-center rounded-md hover:bg-muted">
              <ChevronLeft size={20} aria-hidden="true" />
            </Link>
            <h1 id="settings-heading" className="text-2xl font-bold tracking-tight">Settings</h1>
          </div>
          <p className="pb-2 text-muted-foreground">Manage the general settings for Agent Anvil Runner.</p>
        </div>
        <div className="mx-6 border-t" />
        <div className="flex flex-1 px-6 pb-6 pt-7">
          <nav aria-label="Settings navigation" className="w-16 shrink-0 p-2 md:w-60 md:pr-8">
            <NavLink to="/settings/providers" className="flex size-8 items-center gap-2 rounded-md bg-accent px-2 text-sm font-medium text-accent-foreground md:h-9 md:w-full" aria-label="Providers" title="Providers">
              <Terminal size={16} className="shrink-0" aria-hidden="true" />
              <span className="hidden md:inline">Providers</span>
            </NavLink>
          </nav>
          <main className="min-w-0 flex-1 pt-1">
            {hybrid ? <HybridLogin /> : <ProviderConnections supportedProviders={providers} />}
          </main>
        </div>
      </div>
    </div>
  );
}

function Shell() {
  const [owner, setOwner] = useState<{id: string; fixture: boolean; hybrid: boolean; native_available: boolean; providers: string[]}>();
  const [unavailable, setUnavailable] = useState(false);
  useEffect(() => {
    localFetch("/api/session").then(async response => {
      if (!response.ok) throw new Error();
      setOwner(await response.json());
    }).catch(() => setUnavailable(true));
  }, []);
  if (!owner) return <p className="p-8" role="status">{unavailable ? "Open the access link printed by the local launcher." : "Opening local session…"}</p>;
  return <AuthContext.Provider value={{userData: owner}}>
    <BrowserRouter>
      <div className="flex h-dvh min-h-0 flex-col">
        <AppHeader fixture={owner.fixture} />
        {owner.hybrid && <p role="status" className="shrink-0 border-b px-5 py-2 text-sm">TEST MODE · Login UI is simulated. Chat uses real native credentials and provider allowance. OAuth is not being tested.</p>}
        {!owner.native_available && <p role="status" className="shrink-0 border-b px-5 py-2 text-sm text-muted-foreground">
          This host did not pass the native chat isolation check. Preview mode is available.
        </p>}
        <div className="min-h-0 flex-1">
          <Routes>
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="/settings/providers" element={<ProviderSettings providers={owner.providers} hybrid={owner.hybrid} />} />
            <Route path="*" element={<Navigate to="/assistant" replace />} />
          </Routes>
        </div>
      </div>
    </BrowserRouter>
  </AuthContext.Provider>;
}

const dark = matchMedia("(prefers-color-scheme: dark)");
function setTheme() {
  let useDark = dark.matches;
  try {
    const preference = localStorage.getItem("themePreference");
    if (preference === "dark" || preference === "light") {
      useDark = preference === "dark";
    }
  } catch {
    // The browser color scheme also works with site storage disabled.
  }
  document.documentElement.classList.toggle("dark", useDark);
}
dark.addEventListener("change", setTheme);
window.addEventListener("storage", event => { if (event.key === "themePreference") setTheme(); });
setTheme();
createRoot(document.getElementById("root")!).render(<Shell />);
