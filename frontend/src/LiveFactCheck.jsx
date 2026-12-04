import { useState, useEffect, useRef, useMemo } from "react";
import { ArrowLeft, CheckCircle2, XCircle, HelpCircle, AlertTriangle, ChevronDown, Loader2, Square, Upload } from "lucide-react";

// Live video fact-check page: a video plays on the left, the Urdu speech is transcribed and each claim is checked on the right.
// The server (backend/app/live) sends events over Server-Sent Events while it works; this page only displays them.
// The palette is a small copy of App.jsx's (importing it from there would make the two files import each other).
const C = {
  paper: "#FBF8F1", paperRaised: "#FFFFFF", paperSoft: "#F3EEDF", line: "#E4DCC4", ink: "#000000", inkSoft: "#050505", inkFaint: "#131212",
  brand: "#380101", highlight: "#FFD23F", highlightSoft: "#FFF3C4", supported: "#0d5f3d", supportedSoft: "#DEF5E9", refuted: "#64101b",
  refutedSoft: "#FDE1E6", info: "#041053", infoSoft: "#E4E9FF",
};
const DISPLAY = '"Syne", "Segoe UI", sans-serif';
const BODY = '"DM Sans", "Segoe UI", sans-serif';
const MONO = '"DM Mono", ui-monospace, SFMono-Regular, Menlo, monospace';
const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

const VERDICT = {
  Supported: { color: C.supported, bg: C.supportedSoft, Icon: CheckCircle2 },
  Refuted: { color: C.refuted, bg: C.refutedSoft, Icon: XCircle },
  "Not Enough Evidence": { color: "#8A6A00", bg: C.highlightSoft, Icon: HelpCircle },
  Mixed: { color: "#B45309", bg: C.highlightSoft, Icon: AlertTriangle },
};

const clock = (seconds) => {
  const s = Math.max(0, Math.floor(seconds || 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

function Chip({ verdict, verdictUr, status }) {
  if (status && status !== "Fact") {
    return (
      <span className="inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold" style={{ color: C.inkFaint, backgroundColor: C.paperSoft, fontFamily: BODY }}>
        {status === "Opinion" ? "Opinion: not checked" : "Not a factual claim"}
      </span>
    );
  }
  const style = VERDICT[verdict] || { color: C.inkFaint, bg: C.paperSoft, Icon: HelpCircle };
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold" style={{ color: style.color, backgroundColor: style.bg, fontFamily: BODY }}>
      <style.Icon className="w-3.5 h-3.5" />
      {verdictUr ? `${verdictUr} (${verdict})` : verdict || "Checking…"}
    </span>
  );
}

function ClaimRow({ claim }) {
  const [open, setOpen] = useState(false);
  const isFact = !claim.status || claim.status === "Fact";
  const decided = claim.verdict === "Supported" || claim.verdict === "Refuted";
  return (
    <div className="rounded-lg overflow-hidden" style={{ border: `1.5px solid ${C.line}`, backgroundColor: C.paperRaised }}>
      <button onClick={() => setOpen((o) => !o)} className="w-full flex items-center justify-between gap-3 px-3 py-2 text-left">
        <span className="text-sm min-w-0" style={{ color: C.ink, fontFamily: BODY }}>{claim.claim}{claim.repeat ? "  (said again)" : ""}</span>
        <span className="flex items-center gap-2 shrink-0">
          <Chip verdict={claim.verdict} verdictUr={claim.verdict_ur} status={claim.status} />
          <ChevronDown className="w-4 h-4" style={{ color: C.inkFaint, transform: open ? "none" : "rotate(-90deg)", transition: "transform 0.2s ease" }} />
        </span>
      </button>
      {open && (
        <div className="px-3 pb-3 pt-1 text-xs space-y-1.5" style={{ color: C.inkSoft, fontFamily: BODY }}>
          {isFact && claim.confidence != null && <div>Confidence: <b>{claim.confidence}%</b>{claim.uncertain ? " · the transcript of this sentence is uncertain" : ""}</div>}
          {/* the passage found for an unclear claim did not settle it and is often unrelated: it is not shown as evidence */}
          {claim.evidence && decided && <div><b>Evidence:</b> {claim.evidence}</div>}
          {!decided && isFact && <div>No decisive evidence was found{claim.wikipedia_checked ? " (the corpora and Wikipedia were checked)" : ""}.</div>}
          {claim.source && decided && <div><b>Source:</b> {claim.source}{claim.wikipedia_checked ? " (Wikipedia was checked)" : ""}</div>}
          {claim.reason && <div style={{ color: C.inkFaint }}>{claim.reason}</div>}
        </div>
      )}
    </div>
  );
}

export default function LiveFactCheck({ onBack }) {
  const [file, setFile] = useState(null);
  const [videoUrl, setVideoUrl] = useState(null);
  const [phase, setPhase] = useState("idle"); // idle | uploading | running | done | error
  const [message, setMessage] = useState("");
  const [checkMessage, setCheckMessage] = useState("");
  const [elapsed, setElapsed] = useState(0);
  const startedAt = useRef(0);
  const [lines, setLines] = useState({});      // utterance index -> transcript event
  const [claims, setClaims] = useState({});    // utterance index -> [claim events]
  const [progress, setProgress] = useState(null);
  const [problems, setProblems] = useState([]);
  const [playhead, setPlayhead] = useState(0);
  const [syncWithVideo, setSyncWithVideo] = useState(true);
  const [follow, setFollow] = useState(true);
  const videoRef = useRef(null);
  const sourceRef = useRef(null);
  const sessionRef = useRef(null);
  const listRef = useRef(null);
  const rowRefs = useRef({});

  useEffect(() => () => { sourceRef.current?.close(); }, []);
  useEffect(() => {
    if (phase !== "uploading" && phase !== "running") return undefined;
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - startedAt.current) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [phase]);
  useEffect(() => () => { if (videoUrl) URL.revokeObjectURL(videoUrl); }, [videoUrl]);

  const pick = (event) => {
    const chosen = event.target.files?.[0];
    if (!chosen) return;
    setFile(chosen);
    setVideoUrl((previous) => { if (previous) URL.revokeObjectURL(previous); return URL.createObjectURL(chosen); });
    setPhase("idle"); setMessage(""); setLines({}); setClaims({}); setProgress(null); setProblems([]);
  };

  const listen = (sessionId) => {
    const source = new EventSource(`${API_BASE}/api/live/sessions/${sessionId}/events`);
    sourceRef.current = source;
    const on = (type, handler) => source.addEventListener(type, (e) => handler(JSON.parse(e.data)));
    // two workers report separately: the speech worker (loading, transcribing) and the checking worker
    on("status", (e) => (e.stage === "checking" ? setCheckMessage(e.message || "") : setMessage(e.message || "")));
    on("transcript", (e) => setLines((previous) => ({ ...previous, [e.index]: e })));
    on("claim", (e) => setClaims((previous) => ({ ...previous, [e.index]: [...(previous[e.index] || []), e] })));
    // utterances are checked several at a time and can finish out of order: the bar only moves forward
    on("progress", (e) => setProgress((previous) => ({ ...e, done: Math.max(previous?.done || 0, e.done), seconds_processed: Math.max(previous?.seconds_processed || 0, e.seconds_processed) })));
    on("done", () => { setPhase("done"); setMessage("Finished: every sentence has been checked."); setCheckMessage(""); source.close(); });
    // "error" is both the name of the server's error events (they carry data) and of the browser's connection errors (they do not)
    source.addEventListener("error", (e) => {
      if (e.data) {
        const detail = JSON.parse(e.data);
        setProblems((previous) => [...previous, detail.message]);
        if (detail.fatal) { setPhase("error"); setMessage(detail.message); source.close(); }
      } else if (source.readyState === EventSource.CLOSED) {
        setPhase((current) => (current === "running" ? "error" : current));
        setMessage("The connection to the server was lost.");
      }
    });
  };

  const start = async () => {
    if (!file) return;
    setPhase("uploading"); setMessage("Sending the video to the local server…"); setCheckMessage(""); startedAt.current = Date.now(); setElapsed(0);
    setLines({}); setClaims({}); setProgress(null); setProblems([]);
    try {
      const response = await fetch(`${API_BASE}/api/live/sessions?filename=${encodeURIComponent(file.name)}`, { method: "POST", body: file });
      if (!response.ok) {
        const detail = await response.json().catch(() => ({}));
        throw new Error(detail.detail || `Server error ${response.status}`);
      }
      const info = await response.json();
      sessionRef.current = info.session_id;
      setPhase("running"); setMessage("Listening… press play: results appear as the video reaches them.");
      listen(info.session_id);
    } catch (error) {
      setPhase("error"); setMessage(error.message || "Could not start.");
    }
  };

  const stop = async () => {
    sourceRef.current?.close();
    if (sessionRef.current) await fetch(`${API_BASE}/api/live/sessions/${sessionRef.current}`, { method: "DELETE" }).catch(() => {});
    setPhase("idle"); setMessage("Stopped.");
  };

  const rows = useMemo(() => Object.values(lines).sort((a, b) => a.index - b.index), [lines]);
  const visible = syncWithVideo ? rows.filter((row) => row.t0 <= playhead + 0.5) : rows;
  const currentIndex = useMemo(() => {
    let found = -1;
    rows.forEach((row) => { if (row.t0 <= playhead + 0.25) found = row.index; });
    return found;
  }, [rows, playhead]);

  useEffect(() => {
    if (!follow || currentIndex < 0) return;
    const row = rowRefs.current[currentIndex];
    const box = listRef.current;
    if (row && box) box.scrollTo({ top: Math.max(0, row.offsetTop - 60), behavior: "smooth" });
  }, [currentIndex, follow, visible.length]);

  const seek = (seconds) => { if (videoRef.current) { videoRef.current.currentTime = Math.max(0, seconds - 0.1); videoRef.current.play(); } };
  const waiting = rows.length - visible.length;
  const allClaims = Object.values(claims).flat();
  const tally = ["Supported", "Refuted", "Not Enough Evidence"].map((v) => [v, allClaims.filter((c) => c.verdict === v && !c.repeat).length]);
  const download = () => {
    const blob = new Blob([JSON.stringify({ file: file?.name, transcript: rows, claims: allClaims }, null, 1)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `live-fact-check-${(file?.name || "video").replace(/\.[^.]+$/, "")}.json`;
    link.click();
    URL.revokeObjectURL(link.href);
  };

  return (
    <div className="min-h-screen px-4 sm:px-8 py-6" style={{ backgroundColor: C.paper, fontFamily: BODY }}>
      <div className="max-w-6xl mx-auto">
        <div className="flex items-center justify-between mb-5">
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight" style={{ color: C.ink, fontFamily: DISPLAY }}>Live video fact-check</h1>
          <button onClick={onBack} className="inline-flex items-center gap-1.5 text-sm font-semibold" style={{ color: C.inkSoft }}>
            <ArrowLeft className="w-4 h-4" /> Back
          </button>
        </div>
        <p className="text-sm mb-5 max-w-3xl" style={{ color: C.inkSoft }}>
          Pick a video with Urdu speech. The server transcribes it on this computer, extracts the claims and checks them against the corpora and Wikipedia
          while you watch. Transcripts can contain mistakes in names and numbers; uncertain sentences are marked.
        </p>

        <div className="grid lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] gap-6 items-start">
          <div className="lg:sticky lg:top-4">
            <div className="rounded-2xl overflow-hidden" style={{ border: `2px solid ${C.ink}`, boxShadow: `5px 5px 0 ${C.line}`, backgroundColor: C.paperRaised }}>
              {videoUrl ? (
                <video ref={videoRef} src={videoUrl} controls className="w-full bg-black" onTimeUpdate={(e) => setPlayhead(e.currentTarget.currentTime)} onSeeked={(e) => setPlayhead(e.currentTarget.currentTime)} />
              ) : (
                <div className="flex flex-col items-center justify-center gap-3 py-20 text-sm" style={{ color: C.inkFaint }}>
                  <Upload className="w-7 h-7" />
                  Choose a video file to begin
                </div>
              )}
              <div className="flex flex-wrap items-center gap-2.5 p-3" style={{ borderTop: `2px solid ${C.ink}` }}>
                <label className="cursor-pointer px-3 py-1.5 rounded-lg text-sm font-semibold" style={{ border: `1.5px solid ${C.ink}`, backgroundColor: C.paperSoft }}>
                  {file ? "Change video" : "Choose video"}
                  <input type="file" accept="video/*,audio/*" className="hidden" onChange={pick} disabled={phase === "uploading" || phase === "running"} />
                </label>
                {phase === "running" || phase === "uploading" ? (
                  <button onClick={stop} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-semibold" style={{ border: `1.5px solid ${C.refuted}`, color: C.refuted }}>
                    <Square className="w-3.5 h-3.5" /> Stop
                  </button>
                ) : (
                  <button onClick={start} disabled={!file} className="px-3.5 py-1.5 rounded-lg text-sm font-bold disabled:opacity-40" style={{ backgroundColor: C.brand, color: "#fff" }}>
                    Start live check
                  </button>
                )}
                <span className="text-xs truncate" style={{ color: C.inkFaint, fontFamily: MONO }}>{file ? file.name : ""}</span>
              </div>
            </div>

            <div className="mt-3 text-sm flex items-center gap-2" style={{ color: C.inkSoft }}>
              {(phase === "uploading" || phase === "running") && <Loader2 className="w-4 h-4 animate-spin" />}
              <span>{message}</span>
              {(phase === "uploading" || phase === "running") && <span className="text-xs" style={{ color: C.inkFaint, fontFamily: MONO }}>· working for {clock(elapsed)}</span>}
            </div>
            {checkMessage && phase === "running" && <div className="mt-1 text-xs" style={{ color: C.inkFaint, fontFamily: MONO }}>{checkMessage}</div>}
            {progress && progress.duration ? (
              <div className="mt-2">
                <div className="h-2 rounded-full overflow-hidden" style={{ backgroundColor: C.paperSoft, border: `1px solid ${C.line}` }}>
                  <div className="h-full" style={{ width: `${Math.min(100, (progress.seconds_processed / progress.duration) * 100)}%`, backgroundColor: C.brand, transition: "width 0.4s ease" }} />
                </div>
                <div className="text-xs mt-1" style={{ color: C.inkFaint, fontFamily: MONO }}>
                  checked up to {clock(progress.seconds_processed)} of {clock(progress.duration)} · {progress.done}/{progress.total} sentences
                </div>
              </div>
            ) : null}
            {problems.length > 0 && <div className="mt-2 text-xs" style={{ color: C.refuted }}>{problems.length} problem(s): {problems[problems.length - 1]}</div>}
          </div>

          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <div className="flex items-center gap-3 text-xs" style={{ fontFamily: MONO, color: C.inkSoft }}>
                {tally.map(([name, count]) => (<span key={name} style={{ color: VERDICT[name].color }}>{count} {name === "Not Enough Evidence" ? "unclear" : name.toLowerCase()}</span>))}
              </div>
              <div className="flex items-center gap-3 text-xs" style={{ color: C.inkSoft }}>
                <label className="flex items-center gap-1.5"><input type="checkbox" checked={syncWithVideo} onChange={(e) => setSyncWithVideo(e.target.checked)} /> Sync with video</label>
                <label className="flex items-center gap-1.5"><input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} /> Follow</label>
                <button onClick={download} disabled={rows.length === 0} className="font-semibold underline disabled:opacity-40">Save report</button>
              </div>
            </div>

            <div ref={listRef} className="relative rounded-2xl p-3 space-y-3 overflow-y-auto" style={{ border: `2px solid ${C.ink}`, backgroundColor: C.paperSoft, maxHeight: "72vh", minHeight: "16rem" }}>
              {visible.length === 0 && (
                <div className="text-sm py-10 text-center" style={{ color: C.inkFaint }}>
                  {rows.length > 0 ? `${rows.length} sentence(s) ready. Press play: they appear as the video reaches them.` : "The transcript and verdicts appear here."}
                </div>
              )}
              {visible.map((row) => {
                const rowClaims = claims[row.index] || [];
                const active = row.index === currentIndex;
                return (
                  <div key={row.index} ref={(node) => { rowRefs.current[row.index] = node; }} className="rounded-xl p-3"
                       style={{ backgroundColor: C.paperRaised, border: `2px solid ${active ? C.brand : C.line}`, boxShadow: active ? `3px 3px 0 ${C.highlight}` : "none" }}>
                    <div className="flex items-start gap-3">
                      <button onClick={() => seek(row.t0)} className="shrink-0 text-xs font-bold underline" style={{ fontFamily: MONO, color: C.info }} title="Jump to this moment">{clock(row.t0)}</button>
                      <div className="min-w-0 flex-1">
                        <div className="text-base leading-relaxed" dir="rtl" style={{ color: C.ink }}>{row.text || "(no speech recognised)"}</div>
                        {row.uncertain && <div className="text-xs mt-1" style={{ color: "#8A6A00" }}>Uncertain transcript: names or numbers may be wrong.</div>}
                        {rowClaims[0]?.translation && <div className="text-xs mt-1" style={{ color: C.inkFaint }}>{rowClaims[0].translation}</div>}
                      </div>
                    </div>
                    <div className="mt-2 space-y-1.5">
                      {rowClaims.map((claim, position) => <ClaimRow key={position} claim={claim} />)}
                      {rowClaims.length === 0 && row.text && phase === "running" && (
                        <div className="text-xs flex items-center gap-1.5" style={{ color: C.inkFaint }}><Loader2 className="w-3 h-3 animate-spin" /> checking…</div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
            {waiting > 0 && <div className="text-xs mt-2" style={{ color: C.inkFaint }}>{waiting} more sentence(s) are ready and will appear as the video plays.</div>}
          </div>
        </div>
      </div>
    </div>
  );
}
