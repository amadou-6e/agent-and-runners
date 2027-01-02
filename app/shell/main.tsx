import { createRoot } from "react-dom/client";
import { useEffect, useState } from "react";
import { BrowserRouter, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Activity, Github, MessageSquare, Settings } from "lucide-react";
import AssistantPage from "../frontend/langflow-skill-viewer/assistant/AssistantPage";
import Providers from "./rail/Providers";
import "../frontend/langflow-skill-viewer/providers/providers.css";
import { AuthContext } from "./auth";
import { localFetch } from "./transport";
import "@fontsource-variable/inter/standard.css";
import "@fontsource-variable/jetbrains-mono";
import "./theme.css";
import "../traces/styles.css";
import { TraceRoute } from "../traces/TraceRoute";

function Rail({ fixture }: { fixture: boolean }) {
  const { pathname } = useLocation();
  return (
    <nav className="rail" aria-label="App">
      <svg className="rail-mark" viewBox="0 0 24 24" aria-hidden="true"><path fillRule="evenodd" fill="currentColor" d="M5.5 2.5h13a3 3 0 0 1 3 3v9a3 3 0 0 1-3 3h-7.8L6 21.5v-4h-.5a3 3 0 0 1-3-3v-9a3 3 0 0 1 3-3zM5.6 7.4h4.1v-.9h9v2.2c-2 .2-3.2 1.1-3.6 2.5l1.3 1.8v1.4H9.6V13l1.3-1.8c-.4-1.6-2.300-2.200-5.300-3.800z" /></svg>
      <NavLink to="/assistant" title="Chats" aria-label="Assistant" onClick={event => {
        // Already on the chat: the icon shows or hides the list.
        if (pathname !== "/assistant") return;
        event.preventDefault();
        document.querySelector<HTMLButtonElement>('[aria-label$="conversations"][aria-expanded]')?.click();
      }}><MessageSquare size={17} aria-hidden="true" /></NavLink>
      <NavLink to="/traces" title="Traces" aria-label="Traces"><Activity size={17} aria-hidden="true" /></NavLink>
      <span className="flex-1" />
      {fixture && <small title="Fixture preview: sign-in and replies are synthetic">test</small>}
      <a href="https://github.com/amadou-6e/agent-and-runners" target="_blank" rel="noreferrer" aria-label="GitHub repository" title="GitHub repository"><Github size={17} aria-hidden="true" /></a>
      <NavLink to="/settings/providers" title="Settings" aria-label="Settings"><Settings size={17} aria-hidden="true" /></NavLink>
    </nav>
  );
}

function ProviderSettings({ providers }: { providers: string[] }) {
  const add: string | undefined = useLocation().state?.add;
  return (
    <div className="flex h-full flex-col bg-background">
      <div className="rail-title">Settings</div>
      <main className="min-h-0 flex-1 overflow-y-auto overflow-x-hidden">
        <div className="rail-settings"><h2>Accounts</h2><Providers supported={providers} manage start={add} /></div>
      </main>
    </div>
  );
}

function Shell() {
  const [owner, setOwner] = useState<{id: string; fixture: boolean; native_available: boolean; providers: string[]}>();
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
      <div className="flex h-dvh min-h-0">
        <Rail fixture={owner.fixture} />
        <div className="flex min-h-0 min-w-0 flex-1 flex-col">
        {!owner.native_available && <p role="status" className="shrink-0 border-b px-5 py-2 text-sm text-muted-foreground">
          This host did not pass the native chat isolation check. Preview mode is available.
        </p>}
        <div className="min-h-0 flex-1">
          <Routes>
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="/traces" element={<TraceRoute />} />
            <Route path="/settings/providers" element={<ProviderSettings providers={owner.providers} />} />
            <Route path="*" element={<Navigate to="/assistant" replace />} />
          </Routes>
        </div>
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
