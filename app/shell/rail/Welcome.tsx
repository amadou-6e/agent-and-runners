import { useEffect, useState } from "react";
import { assistantRequest } from "../../frontend/langflow-skill-viewer/assistant/api";
import type { SavedConnection } from "../../frontend/langflow-skill-viewer/assistant/models";
import { agents } from "./agents";
import Providers, { CHANGED } from "./Providers";

/** Empty chat. Signed out you sign in right here; signed in it stays blank. */
export default function Welcome({selected, linked, supportedProviders, onProvider}: {
  selected: string; linked: string; provider: string; supportedProviders?: string[]; pending: boolean;
  onProvider: (provider: string) => void;
}) {
  const [signedOut, setSignedOut] = useState<boolean>();
  agents.choose = onProvider;
  if (supportedProviders) agents.supported = supportedProviders;
  useEffect(() => {
    let current = true;
    const check = () => void assistantRequest<{connections: SavedConnection[]}>("/connections").then(result => {
      if (!current) return;
      agents.signedOut = !result.connections.some(item => item.lifecycle === "connected");
      setSignedOut(agents.signedOut);
    }).catch(() => {});
    check();
    window.addEventListener(CHANGED, check);
    return () => { current = false; window.removeEventListener(CHANGED, check); };
  }, [selected]);
  return (
    <div className="rail-welcome">
      {signedOut && !selected && <Providers supported={agents.supported} onConnected={onProvider} />}
      {linked && <p className="text-xs text-muted-foreground">Linked to an earlier conversation. Its history remains available.</p>}
    </div>
  );
}
