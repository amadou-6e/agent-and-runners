import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { localFetch } from "./transport";

type Profile = { id: string; label: string; provider: string };
type Connection = { connection_id: string; provider: string; label: string; auth_state: string };
type Profiles = { profiles: Profile[]; connections: Connection[] };

/** Simulate consent for a server-approved alias; no credential paths enter this UI. */
export default function HybridLogin() {
  const [data, setData] = useState<Profiles>();
  const [selected, setSelected] = useState<string>();
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function refresh() {
    const response = await localFetch("/api/hybrid/profiles");
    if (!response.ok) throw new Error("hybrid_profiles_unavailable");
    setData(await response.json());
  }
  useEffect(() => { refresh().catch(() => setMessage("Could not load approved test profiles. Retry below.")); }, []);

  async function decide(outcome: "connect" | "cancel" | "fail") {
    if (!selected || busy) return;
    setBusy(true);
    setMessage("");
    try {
      const response = await localFetch("/api/hybrid/connect", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ profile_id: selected, outcome }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail?.code ?? "hybrid_connect_failed");
      setMessage(result.status === "connected"
        ? "All set. Simulated login connected to the native profile. Open Assistant to make a real provider request."
        : result.status === "cancelled" ? "Login cancelled. No new account was connected; existing bindings are unchanged."
        : "Simulated login failed. Existing bindings are unchanged. You can try again.");
      setSelected(undefined);
      await refresh();
    } catch (error) {
      setMessage(`Not connected: ${error instanceof Error ? error.message : "hybrid_connect_failed"}. Check the native profile and retry; no provider login was launched.`);
    } finally { setBusy(false); }
  }

  async function disconnect(id: string) {
    setBusy(true);
    try {
      const response = await localFetch("/api/hybrid/disconnect", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ connection_id: id }),
      });
      if (!response.ok) throw new Error();
      await refresh();
      setMessage("Test binding removed. The external account remains signed in.");
    } catch { setMessage("Could not disconnect the test binding. Wait for active chat to finish and retry."); }
    finally { setBusy(false); }
  }

  return <section className="space-y-5" aria-labelledby="hybrid-title">
    <h2 id="hybrid-title" className="text-xl font-semibold">Hybrid test login</h2>
    <p>Authorization screens are simulated. The selected native account supplies real credentials for chat; provider usage is real. This does not test OAuth.</p>
    {!data && <button type="button" className="rounded border p-2" onClick={() => refresh().catch(() => setMessage("Profiles unavailable. Check the launcher."))}>Retry profiles</button>}
    <div className="space-y-2" aria-label="Approved test profiles">
      {data?.profiles.map(profile => <button key={profile.id} type="button" disabled={busy}
        className="block w-full rounded border p-3 text-left hover:bg-accent" aria-pressed={selected === profile.id}
        onClick={() => { setSelected(profile.id); setMessage(""); }}>
        {profile.label} · {profile.provider}
      </button>)}
    </div>
    {selected && <div className="space-y-3 rounded border p-4" role="group" aria-label="Simulated consent">
      <p>Allow this test app to use the selected external profile for real chat? No credentials will be shown or copied into the workspace.</p>
      <div className="flex flex-wrap gap-3">
        <button type="button" disabled={busy} className="rounded bg-primary px-3 py-2 text-primary-foreground" onClick={() => decide("connect")}>{busy ? "Checking native login…" : "Connect test account"}</button>
        <button type="button" disabled={busy} className="rounded border px-3 py-2" onClick={() => decide("cancel")}>Cancel login</button>
        <button type="button" disabled={busy} className="rounded border px-3 py-2" onClick={() => decide("fail")}>Simulate login failure</button>
      </div>
    </div>}
    <p role="status" aria-live="polite">{message}</p>
    <h3 className="font-semibold">Connected test profiles</h3>
    {data?.connections.length === 0 && <p>No test profiles connected.</p>}
    {data?.connections.map(connection => <div key={connection.connection_id} className="flex items-center justify-between gap-3 rounded border p-3">
      <span>{connection.label} · {connection.auth_state}</span>
      <button type="button" disabled={busy} className="rounded border px-3 py-2" onClick={() => disconnect(connection.connection_id)}>Disconnect test binding</button>
    </div>)}
    <Link to="/assistant" className="inline-block rounded border px-3 py-2">Open Assistant</Link>
  </section>;
}
