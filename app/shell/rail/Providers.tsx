import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { Copy, ExternalLink, RefreshCw, Trash2, X } from "lucide-react";
import ProviderIcon from "../../frontend/langflow-skill-viewer/assistant/ProviderIcon";
import {
  beginLogin, cancelLogin, disconnect, inspectDisconnect, listConnections, readClaudeAttempt, readCodexAttempt,
  readProgress, retryCleanup, saveGoConnection, submitClaudeCode, confirmCodexReplacement,
  ProviderFailure, type DisconnectInfo, type ProviderConnection,
} from "../../frontend/langflow-skill-viewer/providers/api";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { agentName } from "./agents";

type Provider = "codex" | "claude" | "opencode";
type SignIn = {provider: Provider; attempt?: string; url?: string | null; code?: string | null; replace?: string; sent?: boolean};
export const CHANGED = "runner-providers-changed";

const PROBLEMS: Record<string, string> = {
  provider_login_in_progress: "Another sign-in is already running.",
  provider_connection_busy: "A run is using this account. Try again when it finishes.",
  provider_login_expired: "The sign-in expired. Start again.",
  provider_session_required: "Open the access link printed by the launcher, then retry.",
  provider_connection_limit: "No more accounts can be added.",
  provider_account_mismatch: "That is a different account from the saved one.",
};
const problem = (error: unknown) => (error instanceof ProviderFailure && PROBLEMS[error.code]) || "That did not work. Try again.";
const announce = () => {
  window.dispatchEvent(new Event(CHANGED));
  window.dispatchEvent(new Event("focus"));   // the composer reloads its accounts on focus
};

/** Provider rows with the whole sign-in under the row. `manage` also lists saved accounts. */
export default function Providers({supported, manage = false, start, onConnected}: {
  supported: string[]; manage?: boolean; start?: string; onConnected?: (provider: string) => void;
}) {
  const [rows, setRows] = useState<ProviderConnection[]>();
  const [flow, setFlow] = useState<SignIn>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [text, setText] = useState("");
  const [label, setLabel] = useState("");
  const [removal, setRemoval] = useState<{row: ProviderConnection; info: DisconnectInfo}>();
  const connected = useRef(onConnected);
  connected.current = onConnected;

  const load = useCallback(async () => {
    try { setRows(await listConnections()); } catch (failure) { setError(problem(failure)); }
  }, []);
  useEffect(() => { void load(); }, [load]);

  const done = useCallback(async (provider: Provider) => {
    setFlow(undefined); setText(""); setLabel(""); setError("");
    await load();
    announce();
    connected.current?.(provider);
  }, [load]);

  // Follow a running sign-in until the provider reports an outcome.
  useEffect(() => {
    if (!flow?.attempt) return;
    let live = true, timer: number | undefined;
    const poll = async () => {
      try {
        let next: Partial<SignIn> = {};
        let status: string;
        const first = await readProgress(flow.attempt!);
        status = first.status;
        if (["connecting", "verifying", "awaiting_confirmation"].includes(status)) {
          if (flow.provider === "codex") {
            const native = await readCodexAttempt(flow.attempt!);
            status = native.progress.status;
            next = {url: native.authorization_url, code: native.user_code, replace: native.replacement_account?.email};
          } else {
            const native = await readClaudeAttempt(flow.attempt!);
            status = native.progress.status;
            next = {url: native.authorization_url};
          }
        }
        if (!live) return;
        if (status === "connected" || status === "duplicate") return void done(flow.provider);
        if (["failed", "expired", "cancelled"].includes(status)) {
          setFlow(undefined);
          if (status !== "cancelled") setError(status === "expired" ? PROBLEMS.provider_login_expired : "Sign-in failed. Try again.");
          return;
        }
        setFlow(current => current && current.attempt === flow.attempt ? {...current, ...next} : current);
      } catch (failure) {
        if (!live) return;
        setError(problem(failure));
      }
      timer = window.setTimeout(poll, 1500);
    };
    void poll();
    return () => { live = false; window.clearTimeout(timer); };
  }, [flow?.attempt, flow?.provider, done]);

  const connect = useCallback(async (provider: Provider, connection?: string) => {
    setError(""); setText(""); setLabel("");
    if (provider === "opencode") return setFlow({provider});
    setBusy(true); setFlow({provider});
    try {
      const result = await beginLogin(connection, provider);
      setFlow({provider, attempt: result.progress.attempt_id, url: result.authorization_url, code: result.user_code});
    } catch (failure) { setFlow(undefined); setError(problem(failure)); }
    finally { setBusy(false); }
  }, []);
  // "start" opens one provider's sign-in straight away.
  const started = useRef(false);
  useEffect(() => {
    if (!start || started.current) return;
    started.current = true;
    void connect(start as Provider);
  }, [start, connect]);

  async function cancel() {
    const attempt = flow?.attempt;
    setFlow(undefined); setText(""); setError("");
    if (attempt) try { await cancelLogin(attempt); } catch (failure) { setError(problem(failure)); }
  }
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!flow || !text.trim()) return;
    setBusy(true); setError("");
    try {
      if (flow.provider === "opencode") {
        await saveGoConnection(text.trim(), label.trim() || "OpenCode Go");
        await done("opencode");
      } else {
        await submitClaudeCode(flow.attempt!, text.trim());
        setText(""); setFlow(current => current && {...current, sent: true});
      }
    } catch (failure) { setError(problem(failure)); }
    finally { setBusy(false); }
  }
  async function askDisconnect(row: ProviderConnection) {
    setError("");
    try { setRemoval({row, info: await inspectDisconnect(row.connection_id)}); } catch (failure) { setError(problem(failure)); }
  }
  async function remove() {
    const info = removal!.info;
    setRemoval(undefined);
    try { await disconnect(info); await load(); announce(); } catch (failure) { setError(problem(failure)); }
  }

  const link = (url: string, name: string) => (
    <p className="rail-link">
      <a href={url} target="_blank" rel="noopener noreferrer">Open {name}<ExternalLink size={12} aria-hidden="true" /></a>
      <button type="button" aria-label="Copy sign-in address" title="Copy sign-in address" onClick={() => void navigator.clipboard?.writeText(url).catch(() => {})}><Copy size={13} /></button>
    </p>
  );
  function panel(provider: Provider): ReactNode {
    if (flow?.provider !== provider) return null;
    if (provider === "opencode") return (
      <form className="rail-step" onSubmit={submit}>
        <input aria-label="Connection name" placeholder="Name (optional)" maxLength={100} value={label} onChange={event => setLabel(event.target.value)} />
        <input aria-label="OpenCode Go key" placeholder="OpenCode Go key" type="password" autoComplete="off" value={text} onChange={event => setText(event.target.value)} />
        <div><a href="https://opencode.ai/console" target="_blank" rel="noopener noreferrer">Get a key</a><span className="flex-1" /><button type="submit" disabled={busy || !text.trim()}>Save</button></div>
      </form>
    );
    if (provider === "codex") return (
      <div className="rail-step" role="status">
        {flow.replace ? <div><span>Use {flow.replace}?</span><span className="flex-1" /><button type="button" onClick={() => void confirmCodexReplacement(flow.attempt!).catch(failure => setError(problem(failure)))}>Use account</button></div>
          : flow.code ? <>
            <div><code aria-label="Sign-in code">{flow.code}</code><button type="button" aria-label="Copy code" title="Copy code" onClick={() => void navigator.clipboard?.writeText(flow.code!).catch(() => {})}><Copy size={13} /></button></div>
            {flow.url && link(flow.url, "ChatGPT")}
            <small>Enter the code there. This updates by itself.</small>
          </> : <small>Getting a code…</small>}
      </div>
    );
    return (
      <form className="rail-step" onSubmit={submit}>
        {flow.url ? <>
          {link(flow.url, "Claude")}
          <div><input aria-label="Claude sign-in code" placeholder="Paste the code from Claude" type="password" autoComplete="off" value={text} onChange={event => setText(event.target.value)} />
            <button type="submit" disabled={busy || !text.trim() || flow.sent}>{flow.sent ? "Checking…" : "Finish"}</button></div>
        </> : <small role="status">Preparing sign-in…</small>}
      </form>
    );
  }

  return (
    <div className="rail-providers">
      {manage && rows?.map(row => (
        <div key={row.connection_id} className="rail-account">
          <ProviderIcon provider={row.provider} monochrome className="h-4 w-4" />
          <span className="rail-account-name" title={row.label}>{row.label}</span>
          <span className={row.auth_state === "ready" || row.method === "opencode_go_key" ? "rail-ok" : "rail-bad"}
            title={row.lifecycle === "connected" ? row.auth_state : row.lifecycle} />
          <span className="flex-1" />
          {row.lifecycle === "cleanup_required" && <button type="button" onClick={() => void retryCleanup(row.connection_id).then(load).catch(failure => setError(problem(failure)))}>Retry cleanup</button>}
          {row.provider !== "opencode" && row.lifecycle === "connected" && ["expired", "reauthorization_required", "revoked"].includes(row.auth_state)
            && <button type="button" onClick={() => void connect(row.provider, row.connection_id)}>Reconnect</button>}
          <button type="button" aria-label={`Disconnect ${row.label}`} title="Disconnect" disabled={row.lifecycle !== "connected"} onClick={() => void askDisconnect(row)}><Trash2 size={14} /></button>
        </div>
      ))}
      {manage && <div className="rail-subhead"><h2>Add</h2><span className="flex-1" /><button type="button" aria-label="Refresh" title="Refresh" onClick={() => void load()}><RefreshCw size={13} /></button></div>}
      <ul className="rail-connect" aria-label="Connect a provider">
        {supported.map(id => {
          const provider = id as Provider;
          return (
            <li key={provider}>
              <div>
                <ProviderIcon provider={provider} monochrome className="h-4 w-4" />
                <span>{agentName(provider)}</span>
                {flow?.provider === provider
                  ? <button type="button" aria-label="Cancel sign-in" title="Cancel" onClick={() => void cancel()}><X size={14} /></button>
                  : <button type="button" aria-label={`Connect ${agentName(provider)}`} disabled={busy || Boolean(flow)} onClick={() => void connect(provider)}>Connect</button>}
              </div>
              {panel(provider)}
            </li>
          );
        })}
      </ul>
      {error && <p role="alert" className="rail-error">{error}</p>}
      <Dialog open={Boolean(removal)} onOpenChange={open => { if (!open) setRemoval(undefined); }}>
        <DialogContent className="rail-dialog">
          <DialogTitle className="text-sm">Disconnect {removal?.row.label}?</DialogTitle>
          <DialogDescription>
            {removal?.info.active_runs ? `${removal.info.active_runs} active run${removal.info.active_runs === 1 ? "" : "s"} will stop. ` : ""}
            You would have to sign in again. Your provider account is unchanged.
          </DialogDescription>
          <div className="flex justify-end gap-2">
            <button type="button" autoFocus onClick={() => setRemoval(undefined)}>Cancel</button>
            <button type="button" className="rail-danger" onClick={() => void remove()}>Disconnect</button>
          </div>
        </DialogContent>
      </Dialog>
    </div>
  );
}
