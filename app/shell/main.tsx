import { createRoot } from "react-dom/client";
import { useEffect, useState } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes } from "react-router-dom";
import AssistantPage from "../frontend/langflow-skill-viewer/assistant/AssistantPage";
import ProviderConnections from "../frontend/langflow-skill-viewer/providers/ProviderConnections";
import { AuthContext } from "./auth";
import { localFetch } from "./transport";
import "./theme.css";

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
      <div className="flex h-screen min-h-0 flex-col">
        <nav className="flex shrink-0 items-center gap-5 border-b px-5 py-3" aria-label="App">
          <strong>Agent and Runners</strong>
          {owner.fixture && <span className="text-sm text-muted-foreground">Fixture preview</span>}
          <Link to="/assistant">Chat</Link>
          <Link to="/settings/providers">Providers</Link>
        </nav>
        {!owner.native_available && <p role="status" className="shrink-0 border-b px-5 py-2 text-sm text-muted-foreground">
          This host did not pass the native chat isolation check. Preview mode is available.
        </p>}
        <div className="min-h-0 flex-1">
          <Routes>
            <Route path="/assistant" element={<AssistantPage />} />
            <Route path="/settings/providers" element={<div className="h-full overflow-y-auto p-5"><ProviderConnections supportedProviders={owner.providers} /></div>} />
            <Route path="*" element={<Navigate to="/assistant" replace />} />
          </Routes>
        </div>
      </div>
    </BrowserRouter>
  </AuthContext.Provider>;
}

const dark = matchMedia("(prefers-color-scheme: dark)");
function setTheme() { document.documentElement.classList.toggle("dark", dark.matches); }
dark.addEventListener("change", setTheme);
setTheme();
createRoot(document.getElementById("root")!).render(<Shell />);
