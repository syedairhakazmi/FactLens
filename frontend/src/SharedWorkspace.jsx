import { useState } from "react";
import { Link2, UsersRound, X, Copy, Check, Radio, Unplug } from "lucide-react";

export default function SharedWorkspace({ workspaceId, status, onCreate, onJoin, onDisconnect }) {
  const [open, setOpen] = useState(false);
  const [entry, setEntry] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");

  const copyLink = async () => {
    const url = new URL(window.location.href);
    url.searchParams.set("workspace", workspaceId);
    try {
      await navigator.clipboard.writeText(url.toString());
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setError("Could not copy automatically. Copy the address bar link after connecting.");
    }
  };

  const create = async () => {
    setBusy(true); setError("");
    try { await onCreate(); }
    catch (e) { setError(e.message || "Could not create a shared workspace."); }
    finally { setBusy(false); }
  };

  const join = async (event) => {
    event.preventDefault();
    const value = entry.trim();
    if (!value) return;
    setBusy(true); setError("");
    try { await onJoin(value); setEntry(""); setOpen(false); }
    catch (e) { setError(e.message || "Could not join that workspace."); }
    finally { setBusy(false); }
  };

  return <>
    <button className="fl-workspace-launch" type="button" onClick={() => setOpen(true)} aria-label="Share this FactLens workspace">
      {workspaceId ? <Radio /> : <UsersRound />}
      <span>{workspaceId ? "Workspace shared" : "Share workspace"}</span>
      {workspaceId && <i className={status === "connected" ? "is-connected" : ""} />}
    </button>
    {open && <div className="fl-workspace-scrim" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setOpen(false); }}>
      <section className="fl-workspace-dialog" role="dialog" aria-modal="true" aria-labelledby="fl-workspace-title">
        <button className="fl-workspace-close" type="button" onClick={() => setOpen(false)} aria-label="Close"><X /></button>
        <span className="fl-workspace-kicker"><UsersRound /> SHARED REVIEW</span>
        <h2 id="fl-workspace-title">Keep this screen in sync</h2>
        <p>Join the same workspace on your phone and laptop. Claim text, analysis progress, results, and completed audio transcripts will appear on every connected screen.</p>
        {workspaceId ? <div className="fl-workspace-connected">
          <span className="fl-workspace-state"><i className={status === "connected" ? "is-connected" : ""} />{status === "connected" ? "Connected to shared workspace" : "Reconnecting to workspace"}</span>
          <code>{workspaceId}</code>
          <div className="fl-workspace-actions">
            <button type="button" onClick={copyLink}>{copied ? <Check /> : <Copy />}{copied ? "Copied link" : "Copy join link"}</button>
            <button type="button" className="is-quiet" onClick={() => { onDisconnect(); setOpen(false); }}><Unplug />Leave workspace</button>
          </div>
        </div> : <>
          <button className="fl-workspace-create" type="button" disabled={busy} onClick={create}><Link2 />{busy ? "Creating…" : "Create a shared workspace"}</button>
          <div className="fl-workspace-divider"><span>OR JOIN AN EXISTING ONE</span></div>
          <form onSubmit={join} className="fl-workspace-join">
            <input value={entry} onChange={(event) => setEntry(event.target.value)} placeholder="Paste a workspace link or code" aria-label="Workspace link or code" />
            <button type="submit" disabled={busy || !entry.trim()}>Join</button>
          </form>
        </>}
        {error && <p className="fl-workspace-error" role="alert">{error}</p>}
        <small>Audio is recorded only on the device whose microphone you start. Its transcript syncs to the other screens after transcription completes. The shared link grants access to this live workspace.</small>
      </section>
    </div>}
  </>;
}
