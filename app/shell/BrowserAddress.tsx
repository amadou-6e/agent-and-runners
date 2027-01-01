import { useRef, useState } from "react";

/** Copy/select fallback for provider pages when an embedded browser blocks popups. */
export function BrowserAddress({url, label = "Sign-in address"}: {url: string; label?: string}) {
  const input = useRef<HTMLInputElement>(null);
  const [status, setStatus] = useState("");
  return <div className="space-y-2">
    <label className="block text-sm">{label}
      <input ref={input} className="pc-account-select mt-1 w-full" readOnly value={url} aria-label={label}
        autoComplete="off" spellCheck={false} onFocus={event => event.currentTarget.select()} />
    </label>
    <button type="button" className="rounded-md border px-3 py-2 text-sm hover:bg-muted" onClick={async () => {
      try { await navigator.clipboard.writeText(url); setStatus("Link copied. Paste it into your browser to finish sign-in."); }
      catch { input.current?.focus(); input.current?.select(); setStatus("Select and copy the address, then paste it into your browser."); }
    }}>Copy address</button>
    <p className="gc-muted text-sm">If the sign-in page does not open here, copy its address to your browser, then return to this app.</p>
    {status && <p role="status" className="gc-muted text-sm">{status}</p>}
  </div>;
}
