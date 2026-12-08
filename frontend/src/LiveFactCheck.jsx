import { useState, useEffect, useRef, useMemo, useCallback } from "react";
import {
  ArrowLeft, ArrowRight, CheckCircle2, XCircle, HelpCircle, AlertTriangle, ChevronDown,
  Loader2, Square, Upload, Radio, Ear, ShieldCheck, Sparkles, Activity,
  Search, X, Download, BookmarkPlus, Trash2, Printer, Repeat2, FileText,
  Languages, Database, AudioLines,
} from "lucide-react";
import ThemeToggle from "./ThemeToggle.jsx";
import PresentationToggle from "./PresentationToggle.jsx";
import { C, DISPLAY, BODY, MONO } from "./theme.js";

const API_BASE = import.meta.env.VITE_API_URL || (typeof window !== "undefined"
  ? `${window.location.protocol}//${window.location.hostname}:8000`
  : "http://localhost:8000");

const VERDICT = {
  Supported: { color: C.supported, bg: C.supportedSoft, Icon: CheckCircle2 },
  Refuted: { color: C.refuted, bg: C.refutedSoft, Icon: XCircle },
  "Not Enough Evidence": { color: C.warn, bg: C.warnSoft, Icon: HelpCircle },
  Mixed: { color: C.mixed, bg: C.mixedSoft, Icon: AlertTriangle },
};

const looksUrdu = (text) => /[\u0600-\u06FF]/.test(text || "");

// How much of a sentence to show at the current playhead, so the line is written while it is spoken.
function writtenSoFar(text, t0, t1, playhead, sync) {
  if (!text) return "";
  if (!sync) return text;
  const start = Number(t0) || 0;
  const end = Math.max(Number(t1) || start + 0.4, start + 0.4);
  if (playhead >= end - 0.08) return text;
  if (playhead <= start) return "";
  const count = Math.max(1, Math.ceil(text.length * Math.min(1, (playhead - start) / (end - start))));
  return text.slice(0, count);
}

const statusLabel = (status) => (status === "Opinion" ? "Opinion · not checked" : status === "Untranslated" ? "Could not translate · not checked" : "Not a factual claim");

const clock = (seconds) => {
  const s = Math.max(0, Math.floor(seconds || 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

function Chip({ verdict, verdictUr, status }) {
  if (status && status !== "Fact") {
    return (
      <span className="inline-flex items-center rounded-full px-2.5 py-1 text-xs font-semibold" style={{ color: C.inkFaint, backgroundColor: C.paperSoft, fontFamily: BODY }}>
        {statusLabel(status)}
      </span>
    );
  }
  const style = VERDICT[verdict] || { color: C.inkFaint, bg: C.paperSoft, Icon: HelpCircle };
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold fl-pop-in" style={{ color: style.color, backgroundColor: style.bg, border: `1px solid color-mix(in srgb, ${style.color} 26%, transparent)`, fontFamily: BODY }}>
      <style.Icon className="w-3.5 h-3.5" />
      {verdictUr ? `${verdictUr} (${verdict})` : verdict || "Checking…"}
    </span>
  );
}

function ClaimRow({ claim, onReplayContext }) {
  const [open, setOpen] = useState(false);
  const isFact = !claim.status || claim.status === "Fact";
  const decided = claim.verdict === "Supported" || claim.verdict === "Refuted";
  return (
    <div className="rounded-lg overflow-hidden fl-rise" style={{ border: `1px solid ${C.line}`, backgroundColor: C.paperRaised }}>
      <div className="flex items-center gap-1.5">
        <button onClick={() => setOpen((o) => !o)} className="flex min-w-0 flex-1 items-center justify-between gap-3 px-3 py-2 text-left">
          <span className="text-sm min-w-0" style={{ color: C.ink, fontFamily: BODY }}>{claim.claim}{claim.repeat ? "  (said again)" : ""}</span>
          <span className="flex items-center gap-2 shrink-0">
            <Chip verdict={claim.verdict} verdictUr={claim.verdict_ur} status={claim.status} />
            <ChevronDown className="w-4 h-4" style={{ color: C.inkFaint, transform: open ? "none" : "rotate(-90deg)", transition: "transform 0.2s ease" }} />
          </span>
        </button>
        {onReplayContext && <button type="button" onClick={onReplayContext} className="fl-context-replay-trigger" title="Replay a few seconds around this claim" aria-label="Replay surrounding context"><Repeat2 className="w-4 h-4" /></button>}
      </div>
      {open && (
        <div className="px-3 pb-3 pt-1 text-xs space-y-1.5 fl-expand" style={{ color: C.inkSoft, fontFamily: BODY }}>
          {isFact && claim.confidence != null && <div>Confidence: <b>{claim.confidence}%</b>{claim.uncertain ? " · transcript uncertain" : ""}</div>}
          {claim.evidence && decided && <div><b>Evidence:</b> {claim.evidence}</div>}
          {!decided && isFact && <div>No decisive evidence was found{claim.wikipedia_checked ? " (corpora + Wikipedia checked)" : ""}.</div>}
          {claim.source && decided && <div><b>Source:</b> {claim.source}{claim.wikipedia_checked ? " · Wikipedia checked" : ""}</div>}
          {claim.reason && <div style={{ color: C.inkFaint }}>{claim.reason}</div>}
        </div>
      )}
    </div>
  );
}

function PipelinePulse({ phase, hearingCount, transcriptCount, claimCount }) {
  const live = phase === "uploading" || phase === "running";
  const stages = [
    { key: "hear", label: "Hearing", Icon: Ear, active: live, count: hearingCount, tone: C.info },
    { key: "asr", label: "Transcribing", Icon: Radio, active: live && hearingCount > transcriptCount, count: transcriptCount, tone: C.brand },
    { key: "check", label: "Fact checking", Icon: ShieldCheck, active: live && transcriptCount > claimCount, count: claimCount, tone: C.supported },
  ];
  return (
    <div className="fl-live-pipeline grid grid-cols-3 gap-2">
      {stages.map((stage) => (
        <div
          key={stage.key}
          className={`fl-live-stage rounded-xl px-3 py-2.5 ${stage.active ? "is-active" : ""}`}
          style={{
            backgroundColor: C.paperRaised,
            border: `1px solid ${stage.active ? stage.tone : C.line}`,
            boxShadow: stage.active ? `0 0 0 1px color-mix(in srgb, ${stage.tone} 30%, transparent)` : "none",
          }}
        >
          <span className="fl-live-stage-beam" aria-hidden="true" />
          <div className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-wider" style={{ color: stage.active ? stage.tone : C.inkFaint, fontFamily: MONO }}>
            <stage.Icon className={`w-3.5 h-3.5 ${stage.active ? "fl-blink" : ""}`} />
            {stage.label}
          </div>
          <div className="mt-1 text-lg font-extrabold tabular-nums" style={{ color: C.ink, fontFamily: DISPLAY }}>{stage.count}</div>
        </div>
      ))}
    </div>
  );
}

function WaveBars({ active }) {
  if (!active) return null;
  return (
    <div className="flex items-end gap-0.5 h-5" aria-hidden="true">
      {[0, 1, 2, 3, 4, 5, 6].map((i) => (
        <span
          key={i}
          className="fl-wave-bar w-1 rounded-full"
          style={{
            background: "linear-gradient(180deg, var(--fl-btn-a), var(--fl-btn-b))",
            animationDelay: `${i * 0.09}s`,
            height: "100%",
          }}
        />
      ))}
    </div>
  );
}

export default function LiveFactCheck({ onBack, onReviewLanguage, CursorPixelGrid }) {
  const [file, setFile] = useState(null);
  const [videoUrl, setVideoUrl] = useState(null);
  const [phase, setPhase] = useState("idle");
  const [message, setMessage] = useState("");
  const [checkMessage, setCheckMessage] = useState("");
  const [elapsed, setElapsed] = useState(0);
  const startedAt = useRef(0);
  const [lines, setLines] = useState({});
  const [pending, setPending] = useState({});
  const [claims, setClaims] = useState({});
  // per line: which whole sentences the backend checked with it; carried = it ends inside a sentence finished by the next line
  const [assembled, setAssembled] = useState({});
  const [progress, setProgress] = useState(null);
  const [problems, setProblems] = useState([]);
  const [playhead, setPlayhead] = useState(0);
  const [videoDuration, setVideoDuration] = useState(0);
  // Write each line as the playhead reaches it, instead of showing the whole transcript first.
  const [syncWithVideo, setSyncWithVideo] = useState(true);
  // Optional: pause the video when transcription falls behind. Off so playback stays continuous.
  const [paceVideo, setPaceVideo] = useState(false);
  const [pauseOnRefuted, setPauseOnRefuted] = useState(false);
  const [bookmarks, setBookmarks] = useState([]);
  const [bookmarkContext, setBookmarkContext] = useState(null);
  const [bookmarkNote, setBookmarkNote] = useState("");
  const [contextLoop, setContextLoop] = useState(null);
  const [follow, setFollow] = useState(true);
  const [transcriptSearch, setTranscriptSearch] = useState("");
  const [verdictFilter, setVerdictFilter] = useState("all");
  const [language, setLanguage] = useState("auto");
  const [detectedLanguage, setDetectedLanguage] = useState(null);
  const [waitingOnPipeline, setWaitingOnPipeline] = useState(false);
  const [mode, setMode] = useState("stream");
  const videoRef = useRef(null);
  const sourceRef = useRef(null);
  const sessionRef = useRef(null);
  // uploaded video (file mode): it starts playing as soon as the first sentence is transcribed, and the rest is transcribed
  // and checked while it plays
  const playbackStarted = useRef(false);
  // file mode: true while the backend is still transcribing, so the video waits at a sentence that is not written yet
  const transcribing = useRef(false);
  const listRef = useRef(null);
  const rowRefs = useRef({});
  const paceVideoRef = useRef(paceVideo);
  const pauseOnRefutedRef = useRef(pauseOnRefuted);
  const pausedRefutedMoments = useRef(new Set());
  const contextLoopRef = useRef(null);
  const phaseRef = useRef(phase);
  const pipelineTimeRef = useRef(0);
  const heldForPipeline = useRef(false);

  useEffect(() => { paceVideoRef.current = paceVideo; }, [paceVideo]);
  useEffect(() => { pauseOnRefutedRef.current = pauseOnRefuted; }, [pauseOnRefuted]);
  useEffect(() => { phaseRef.current = phase; }, [phase]);
  useEffect(() => () => { sourceRef.current?.close(); }, []);
  useEffect(() => {
    if (phase !== "uploading" && phase !== "running") return undefined;
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - startedAt.current) / 1000)), 1000);
    return () => clearInterval(timer);
  }, [phase]);
  useEffect(() => () => { if (videoUrl) URL.revokeObjectURL(videoUrl); }, [videoUrl]);

  // Only transcribed speech counts. Hearing events arrive as soon as audio is decoded,
  // which can be the whole file before any text exists — pacing on those lets the video finish first.
  const pipelineTime = useMemo(() => {
    const lineEnds = Object.values(lines).map((row) => Number(row.t1 ?? row.t0) || 0);
    return lineEnds.length ? Math.max(...lineEnds) : 0;
  }, [lines]);

  useEffect(() => { pipelineTimeRef.current = pipelineTime; }, [pipelineTime]);

  const resumeIfCaughtUp = useCallback(() => {
    const video = videoRef.current;
    if (!video || phaseRef.current !== "running" || !heldForPipeline.current) return;
    if (video.paused && video.currentTime <= pipelineTime + 0.35) {
      heldForPipeline.current = false;
      setWaitingOnPipeline(false);
      video.play().catch(() => {});
    }
  }, [pipelineTime]);

  useEffect(() => { resumeIfCaughtUp(); }, [pipelineTime, resumeIfCaughtUp]);

  const onVideoTime = (event) => {
    const video = event.currentTarget;
    const now = video.currentTime;
    setPlayhead(now);
    const loop = contextLoopRef.current;
    if (loop && now >= loop.end) {
      video.currentTime = loop.start;
      video.play().catch(() => {});
      setPlayhead(loop.start);
      return;
    }
    if (pauseOnRefutedRef.current) {
      const spokenRows = Object.values(lines).filter((row) => Number(row.t0) <= now + 0.2).sort((a, b) => Number(b.t0) - Number(a.t0));
      const activeRow = spokenRows[0];
      const hasRefutedClaim = activeRow && (claims[activeRow.index] || []).some((claim) => claim.verdict === "Refuted");
      if (hasRefutedClaim && !pausedRefutedMoments.current.has(activeRow.index)) {
        pausedRefutedMoments.current.add(activeRow.index);
        video.pause();
        heldForPipeline.current = false;
        setWaitingOnPipeline(false);
        setMessage(`Paused at ${clock(activeRow.t0)} because a claim was marked refuted. Review the evidence, then resume when ready.`);
        return;
      }
    }
    if (phaseRef.current !== "running" || !(paceVideoRef.current || transcribing.current)) return;
    // Stay with the last transcribed sentence so text and speech stay side by side.
    if (now > pipelineTimeRef.current + 0.35 && !video.paused) {
      video.pause();
      heldForPipeline.current = true;
      setWaitingOnPipeline(true);
      setMessage("Holding the video until this sentence is transcribed…");
    }
  };

  const pick = (event) => {
    const chosen = event.target.files?.[0];
    if (!chosen) return;
    setFile(chosen);
    setVideoDuration(0);
    pausedRefutedMoments.current.clear();
    setBookmarks([]);
    setBookmarkContext(null);
    setVideoUrl((previous) => { if (previous) URL.revokeObjectURL(previous); return URL.createObjectURL(chosen); });
    setPhase("idle"); setMessage(""); setLines({}); setPending({}); setClaims({}); setAssembled({}); setProgress(null); setProblems([]);
    setDetectedLanguage(null); setWaitingOnPipeline(false);
  };

  const listen = (sessionId, batch) => {
    const source = new EventSource(`${API_BASE}/api/live/sessions/${sessionId}/events`);
    sourceRef.current = source;
    playbackStarted.current = !batch;
    transcribing.current = batch;
    const resumeHeld = () => {
      if (heldForPipeline.current && videoRef.current) {
        heldForPipeline.current = false;
        setWaitingOnPipeline(false);
        videoRef.current.play().catch(() => {});
      }
    };
    const playAlongside = () => {
      // the first sentence is transcribed: play the video and write each sentence, with its verdict, as it is spoken
      if (playbackStarted.current) return;
      playbackStarted.current = true;
      setSyncWithVideo(true);
      setMessage("Playing. Each sentence and its fact check appear as it is spoken; verdicts still being checked show as Checking…");
      if (videoRef.current) {
        videoRef.current.currentTime = 0;
        videoRef.current.play().catch(() => {});
      }
    };
    const on = (type, handler) => source.addEventListener(type, (e) => handler(JSON.parse(e.data)));
    on("status", (e) => {
      if (batch && e.stage === "first_line") playAlongside();
      if (batch && e.stage === "transcribed") {
        // nothing more to wait for: a video that ends in music or silence plays to its end
        transcribing.current = false;
        resumeHeld();
      }
      if (e.stage === "checking") setCheckMessage(e.message || "");
      else if (e.stage === "language" && e.language) {
        setDetectedLanguage(e.language);
        setMessage(e.message || "");
      } else setMessage(e.message || "");
    });
    on("hearing", (e) => {
      setPending((previous) => ({ ...previous, [e.index]: e }));
    });
    on("transcript", (e) => {
      if (e.language) setDetectedLanguage(e.language);
      pipelineTimeRef.current = Math.max(pipelineTimeRef.current, Number(e.t1 ?? e.t0) || 0);
      setLines((previous) => ({ ...previous, [e.index]: e }));
      if (batch) playAlongside();
      if (paceVideoRef.current || transcribing.current) resumeHeld();
      setPending((previous) => {
        const next = { ...previous };
        delete next[e.index];
        return next;
      });
    });
    on("assembled", (e) => setAssembled((previous) => ({ ...previous, [e.index]: e })));
    on("claim", (e) => setClaims((previous) => ({ ...previous, [e.index]: [...(previous[e.index] || []), e] })));
    on("progress", (e) => setProgress((previous) => ({
      ...e,
      done: Math.max(previous?.done || 0, e.done),
      seconds_processed: Math.max(previous?.seconds_processed || 0, e.seconds_processed),
    })));
    on("done", () => {
      transcribing.current = false;
      setPhase("done");
      setMessage("Finished. Every spoken sentence has been checked.");
      setCheckMessage("");
      setPending({});
      setWaitingOnPipeline(false);
      source.close();
      if (!batch) videoRef.current?.play?.().catch(() => {});
      else if (!playbackStarted.current) playAlongside();
    });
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

  const release = async () => {
    sourceRef.current?.close();
    sourceRef.current = null;
    const id = sessionRef.current;
    if (!id) return;
    await fetch(`${API_BASE}/api/live/sessions/${id}`, { method: "DELETE" }).catch(() => {});
  };

  const start = async () => {
    if (!file) return;
    setPhase("uploading"); setMessage("Sending the video to the local server…"); setCheckMessage(""); startedAt.current = Date.now(); setElapsed(0);
    setLines({}); setPending({}); setClaims({}); setAssembled({}); setProgress(null); setProblems([]); setDetectedLanguage(null); setWaitingOnPipeline(false);
    pausedRefutedMoments.current.clear();
    await release();
    try {
      // XHR instead of fetch so the page can show how much of the video has actually been sent: a large video (or a server
      // that is still starting) otherwise looks frozen on "Sending…" with no way to tell upload from server time
      const info = await new Promise((resolve, reject) => {
        const xhr = new XMLHttpRequest();
        xhr.open("POST", `${API_BASE}/api/live/sessions?filename=${encodeURIComponent(file.name)}&language=${encodeURIComponent(language)}&mode=file`);
        xhr.responseType = "json";
        xhr.upload.onprogress = (event) => {
          if (event.lengthComputable && event.total > 0) {
            setMessage(`Uploading the video… ${Math.round((event.loaded / event.total) * 100)}%`);
          }
        };
        xhr.upload.onload = () => setMessage("Upload complete. The server is preparing the pipeline…");
        xhr.onload = () => {
          if (xhr.status >= 200 && xhr.status < 300) resolve(xhr.response || {});
          else reject(new Error((xhr.response && xhr.response.detail) || `Server error ${xhr.status}`));
        };
        xhr.onerror = () => reject(new Error("Could not reach the local server. Is it running?"));
        xhr.send(file);
      });
      const batch = (info.mode || "file") === "file";
      setMode(info.mode || "file");
      setSyncWithVideo(!batch);
      sessionRef.current = info.session_id;
      setPhase("running");
      setMessage(batch ? "Transcribing the video. It starts playing, with each sentence and its fact check, as soon as the first sentence is written." : "Playing. Each line is written as it is spoken.");
      listen(info.session_id, batch);
      if (videoRef.current) {
        videoRef.current.currentTime = 0;
        // a file is processed in the backend first; the video waits for the results instead of running ahead of them
        if (!batch) videoRef.current.play().catch(() => {});
      }
    } catch (error) {
      setPhase("error"); setMessage(error.message || "Could not start.");
    }
  };

  const stop = async () => {
    await release();
    setPhase("idle"); setMessage("Stopped."); setPending({}); setWaitingOnPipeline(false);
  };

  const rows = useMemo(() => {
    const byIndex = { ...pending };
    Object.values(lines).forEach((row) => { byIndex[row.index] = { ...byIndex[row.index], ...row, ready: true }; });
    return Object.values(byIndex).sort((a, b) => a.index - b.index);
  }, [lines, pending]);

  const visible = syncWithVideo ? rows.filter((row) => row.t0 <= playhead + 0.5) : rows;
  const filteredVisible = visible.filter((row) => {
    const query = transcriptSearch.trim().toLocaleLowerCase();
    const textMatches = !query || `${row.text || ""} ${(claims[row.index] || []).map((claim) => claim.claim).join(" ")}`.toLocaleLowerCase().includes(query);
    const verdicts = (claims[row.index] || []).map((claim) => claim.verdict);
    const verdictMatches = verdictFilter === "all" || verdicts.includes(verdictFilter);
    return textMatches && verdictMatches;
  });
  const currentIndex = useMemo(() => {
    let found = -1;
    rows.forEach((row) => { if (row.t0 <= playhead + 0.25) found = row.index; });
    return found;
  }, [rows, playhead]);
  const activeLine = rows.find((row) => row.index === currentIndex);
  const activeClaims = useMemo(() => claims[currentIndex] || [], [claims, currentIndex]);
  // a row can hold two or three spoken sentences: its claims come in spoken order, so step through them as the row plays
  const activeClaim = useMemo(() => {
    if (!activeLine || !activeClaims.length) return undefined;
    const start = Number(activeLine.t0) || 0;
    const span = Math.max((Number(activeLine.t1) || start) - start, 0.1);
    const part = Math.min(activeClaims.length - 1, Math.floor(Math.max(0, (playhead - start) / span) * activeClaims.length));
    return activeClaims[Math.max(0, part)];
  }, [activeLine, activeClaims, playhead]);
  // a line with no claims of its own: its sentence goes on into the next line, or it had nothing to check
  const lineWaitLabel = (index) => {
    const done = assembled[index];
    if (!done || (claims[index] || []).length || done.sentences?.length) return "";
    return done.carried ? "Sentence continues on the next line" : "No claim to check in this line";
  };
  const activeWaitLabel = currentIndex >= 0 ? lineWaitLabel(currentIndex) : "";
  const activeSpoken = activeLine?.ready ? writtenSoFar(activeLine.text, activeLine.t0, activeLine.t1, playhead, syncWithVideo) : "";
  const verdictMarkers = useMemo(() => rows.flatMap((row) => {
    if (!row.ready) return [];
    const rowClaims = claims[row.index] || [];
    const result = rowClaims.find((claim) => ["Supported", "Refuted", "Not Enough Evidence", "Mixed"].includes(claim.verdict));
    return result ? [{ index: row.index, time: Number(row.t0) || 0, claim: result }] : [];
  }), [rows, claims]);

  useEffect(() => {
    if (!follow || currentIndex < 0) return;
    const row = rowRefs.current[currentIndex];
    const box = listRef.current;
    if (row && box) box.scrollTo({ top: Math.max(0, row.offsetTop - 60), behavior: "smooth" });
  }, [currentIndex, follow, visible.length]);

  // When follow is on and sync is off, keep the newest arriving row in view.
  useEffect(() => {
    if (!follow || syncWithVideo || visible.length === 0) return;
    const last = visible[visible.length - 1];
    const row = rowRefs.current[last.index];
    const box = listRef.current;
    if (row && box) box.scrollTo({ top: Math.max(0, row.offsetTop - 60), behavior: "smooth" });
  }, [visible.length, follow, syncWithVideo]);

  const stopContextLoop = () => { contextLoopRef.current = null; setContextLoop(null); };
  const seek = (seconds) => { if (videoRef.current) { stopContextLoop(); videoRef.current.currentTime = Math.max(0, seconds - 0.1); videoRef.current.play(); } };
  const replayContext = (start, end) => {
    const video = videoRef.current;
    if (!video || !Number.isFinite(Number(start))) return;
    const loop = { start: Math.max(0, Number(start) - 5), end: Math.min(video.duration || Number(end) + 5, Math.max(Number(end) || Number(start), Number(start)) + 5) };
    if (loop.end <= loop.start) loop.end = Math.max(loop.start + 1, Number(start) + 1);
    contextLoopRef.current = loop;
    setContextLoop(loop);
    video.currentTime = loop.start;
    setPlayhead(loop.start);
    video.play().catch(() => {});
  };
  const waiting = rows.length - visible.length;
  const allClaims = Object.values(claims).flat();
  const uniqueClaims = allClaims.filter((c) => !c.repeat);
  const tally = ["Supported", "Refuted", "Not Enough Evidence"].map((v) => [v, uniqueClaims.filter((c) => c.verdict === v).length]);
  const recapGroups = ["Refuted", "Supported", "Mixed", "Not Enough Evidence"].map((verdict) => {
    const moments = Object.entries(claims).flatMap(([rowIndex, entries]) => {
      const line = rows.find((row) => row.index === Number(rowIndex));
      return (entries || []).filter((claim) => !claim.repeat && claim.verdict === verdict).map((claim) => ({ claim, time: Number(line?.t0) || 0 }));
    }).sort((a, b) => b.time - a.time);
    return { verdict, moments: moments.slice(0, 3), count: moments.length };
  }).filter((group) => group.count > 0);
  const repeatGroups = useMemo(() => {
    const groups = new Map();
    Object.entries(claims).forEach(([rowIndex, entries]) => {
      const line = rows.find((row) => row.index === Number(rowIndex));
      (entries || []).forEach((claim) => {
        if (!claim.claim?.trim() || claim.status !== "Fact") return;
        const key = claim.claim.normalize("NFKC").toLocaleLowerCase().replace(/[^\p{L}\p{N}]+/gu, " ").trim();
        if (!key) return;
        if (!groups.has(key)) groups.set(key, { text: claim.claim, occurrences: [] });
        groups.get(key).occurrences.push({ rowIndex: Number(rowIndex), time: Number(line?.t0) || Number(claim.t0) || 0, verdict: claim.verdict, confidence: claim.confidence, evidence: claim.evidence, source: claim.source });
      });
    });
    return [...groups.values()].map((group) => ({
      ...group,
      occurrences: group.occurrences.filter((item, index, list) => list.findIndex((other) => other.rowIndex === item.rowIndex) === index).sort((a, b) => a.time - b.time),
    })).filter((group) => group.occurrences.length > 1)
      .sort((a, b) => b.occurrences.length - a.occurrences.length || a.occurrences[0].time - b.occurrences[0].time);
  }, [claims, rows]);
  const hearingCount = Object.keys(pending).length + Object.keys(lines).length;
  const transcriptCount = Object.keys(lines).length;
  const transcriptForLanguageReview = rows.filter((row) => row.ready && row.text).map((row) => String(row.text).trim()).filter(Boolean).join("\n").slice(0, 3000);
  const claimUtterances = Object.keys(claims).length;
  const langBadge = detectedLanguage || (language === "auto" ? null : language);

  const openBookmarkComposer = () => {
    const time = videoRef.current?.currentTime ?? playhead;
    videoRef.current?.pause();
    const line = rows.find((row) => row.index === currentIndex);
    setBookmarkContext({
      time,
      claim: activeClaim?.claim || line?.text || "",
      verdict: activeClaim?.verdict || "",
      evidence: activeClaim?.evidence || "",
      source: activeClaim?.source || "",
    });
    setBookmarkNote("");
  };

  const captureVideoFrame = () => {
    const video = videoRef.current;
    if (!video?.videoWidth || !video?.videoHeight) return null;
    try {
      const scale = Math.min(1, 640 / video.videoWidth);
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(video.videoWidth * scale));
      canvas.height = Math.max(1, Math.round(video.videoHeight * scale));
      canvas.getContext("2d")?.drawImage(video, 0, 0, canvas.width, canvas.height);
      return canvas.toDataURL("image/jpeg", 0.72);
    } catch {
      return null;
    }
  };

  const saveBookmark = () => {
    const note = bookmarkNote.trim();
    if (!bookmarkContext || !note) return;
    setBookmarks((previous) => [...previous, { ...bookmarkContext, frame: captureVideoFrame(), note, id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}` }].sort((a, b) => a.time - b.time));
    setBookmarkContext(null);
    setBookmarkNote("");
  };

  const exportBookmarks = () => {
    const report = { file: file?.name || "Video review", exportedAt: new Date().toISOString(), bookmarks: bookmarks.map(({ time, note, claim, verdict, evidence, source, frame }) => ({ time, timestamp: clock(time), note, claim, verdict, evidence, source, frame })) };
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `factlens-review-bookmarks-${(file?.name || "video").replace(/\.[^.]+$/, "")}.json`;
    link.click();
    URL.revokeObjectURL(link.href);
  };

  const exportBookmarkPdf = () => {
    if (!bookmarks.length) return;
    const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" })[character]);
    const generatedAt = new Intl.DateTimeFormat("en-PK", { dateStyle: "long", timeStyle: "short", timeZone: "Asia/Karachi" }).format(new Date());
    const cards = bookmarks.map((bookmark, index) => {
      const tone = VERDICT[bookmark.verdict]?.color || "#52675a";
      const safeFrame = typeof bookmark.frame === "string" && /^data:image\/jpeg;base64,[a-z0-9+/=]+$/i.test(bookmark.frame) ? bookmark.frame : "";
      return `<article class="moment" style="--tone:${escapeHtml(tone)}"><div class="moment-head"><span>MOMENT ${String(index + 1).padStart(2, "0")}</span><b>${escapeHtml(clock(bookmark.time))}</b><strong>${escapeHtml(bookmark.verdict || "Review")}</strong></div><div class="moment-body">${safeFrame ? `<img src="${safeFrame}" alt="Video still at ${escapeHtml(clock(bookmark.time))}">` : `<div class="frame-empty">Frame unavailable</div>`}<div class="moment-copy">${bookmark.claim ? `<section><small>CLAIM</small><p dir="auto">${escapeHtml(bookmark.claim)}</p></section>` : ""}<section class="note"><small>REVIEW NOTE</small><p>${escapeHtml(bookmark.note)}</p></section>${bookmark.evidence ? `<section class="evidence"><small>RETRIEVED EVIDENCE</small><p dir="auto">${escapeHtml(bookmark.evidence)}</p>${bookmark.source ? `<b>${escapeHtml(bookmark.source)}</b>` : ""}</section>` : bookmark.source ? `<section><small>SOURCE</small><p>${escapeHtml(bookmark.source)}</p></section>` : ""}</div></div></article>`;
    }).join("");
    const printWindow = window.open("", "_blank", "width=1000,height=800");
    if (!printWindow) {
      setMessage("Allow popups to create the PDF storyboard. Choose Save as PDF in the print dialog.");
      return;
    }
    const report = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FactLens Video Review Storyboard</title><style>@page{size:A4;margin:14mm}*{box-sizing:border-box}body{margin:0;background:#eef3ef;color:#19271e;font:14px/1.6 Arial,"Noto Nastaliq Urdu",sans-serif}.sheet{max-width:900px;margin:22px auto;padding:32px;border:2px solid #b8ccbd;border-radius:20px;background:#fff}.brand{display:flex;justify-content:space-between;gap:12px;padding-bottom:14px;border-bottom:2px solid #dce5de;color:#245b40;font-size:11px;font-weight:800;letter-spacing:.12em;text-transform:uppercase}.brand span:last-child{color:#65766c;letter-spacing:.02em;text-align:right}.eyebrow{margin:23px 0 5px;color:#357451;font-size:10px;font-weight:800;letter-spacing:.15em;text-transform:uppercase}h1{margin:0;font-size:34px;line-height:1.1;letter-spacing:-.04em}.intro{margin:8px 0 18px;color:#58695e}.meta{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:18px}.meta span{padding:7px 10px;border:1px solid #ccd9d0;border-radius:8px;background:#f2f7f3;color:#405348;font-size:11px}.moment{break-inside:avoid;margin:13px 0;padding:14px;border:1.5px solid #cbd8d0;border-top:4px solid var(--tone);border-radius:14px;background:linear-gradient(140deg,#fff 65%,#f5f8f5)}.moment-head{display:flex;align-items:center;gap:9px;padding-bottom:9px;border-bottom:1px solid #e1e8e3}.moment-head>span{color:#718077;font-size:10px;font-weight:800;letter-spacing:.1em}.moment-head>b{margin-left:auto;color:#245b40;font:750 17px Consolas,monospace}.moment-head>strong{padding:4px 8px;border:1px solid var(--tone);border-radius:999px;color:var(--tone);font-size:10px}.moment-body{display:grid;grid-template-columns:42% 1fr;gap:13px;padding-top:12px}.moment-body img,.frame-empty{width:100%;max-height:210px;min-height:130px;object-fit:cover;border:1px solid #cbd8d0;border-radius:9px}.frame-empty{display:grid;place-items:center;background:#f1f5f2;color:#65766c;font-size:12px}.moment-copy{display:grid;align-content:start;gap:9px}.moment-copy section{padding:8px 10px;border:1px solid #d8e2db;border-radius:9px;background:#f8faf8}.moment-copy section.note{border-color:#c5d9e5;background:#f1f6fa}.moment-copy section.evidence{border-color:#c5dbc9;background:#f1f7f2}.moment-copy small{display:block;margin-bottom:3px;color:#6d8174;font-size:9px;font-weight:800;letter-spacing:.1em}.moment-copy p{margin:0;overflow-wrap:anywhere;white-space:pre-wrap}.moment-copy b{display:block;margin-top:5px;color:#527083;font-size:10px}.footer{margin-top:22px;padding-top:11px;border-top:2px solid #cbd8d0;color:#65766c;font-size:10px;text-align:center}@media(max-width:650px){.sheet{margin:0;padding:20px;border:0;border-radius:0}.moment-body{grid-template-columns:1fr}.moment-body img,.frame-empty{max-height:220px}}@media print{*{-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}body{background:#fff}.sheet{max-width:none;margin:0;padding:0;border:0;border-radius:0}.moment{page-break-inside:avoid}}</style></head><body><main class="sheet"><header class="brand"><span>FactLens</span><span>Video evidence room</span></header><p class="eyebrow">Bookmarked video review</p><h1>Moments worth a closer look</h1><p class="intro">A visual review of selected timestamps, claims, evidence, and reviewer notes.</p><div class="meta"><span><b>Video</b> ${escapeHtml(file?.name || "Video review")}</span><span><b>Saved moments</b> ${bookmarks.length}</span><span><b>Generated</b> ${escapeHtml(generatedAt)} PKT</span></div>${cards}<footer class="footer">FactLens · Model confidence reflects the model assessment and is not a probability of truth.</footer></main><script>window.addEventListener("load",()=>setTimeout(()=>window.print(),300));</script></body></html>`;
    printWindow.document.open();
    printWindow.document.write(report);
    printWindow.document.close();
  };

  const download = () => {
    const blob = new Blob([JSON.stringify({ file: file?.name, language: langBadge || language, transcript: Object.values(lines), claims: allClaims, bookmarks }, null, 2)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `live-fact-check-${(file?.name || "video").replace(/\.[^.]+$/, "")}.json`;
    link.click();
    URL.revokeObjectURL(link.href);
  };

  const downloadSrt = () => {
    const pad = (value, length = 2) => String(value).padStart(length, "0");
    const formatTime = (seconds) => {
      const totalMs = Math.max(0, Math.round((Number(seconds) || 0) * 1000));
      const hours = Math.floor(totalMs / 3600000);
      const minutes = Math.floor((totalMs % 3600000) / 60000);
      const wholeSeconds = Math.floor((totalMs % 60000) / 1000);
      const ms = totalMs % 1000;
      return `${pad(hours)}:${pad(minutes)}:${pad(wholeSeconds)},${pad(ms, 3)}`;
    };
    const subtitleRows = Object.values(lines).filter((row) => row.text?.trim()).sort((a, b) => Number(a.t0) - Number(b.t0));
    const entries = subtitleRows.map((row, index) => {
      const start = Math.max(0, Number(row.t0) || 0);
      const end = Math.max(start + 0.5, Number(row.t1) || start + 2);
      const claimLines = (claims[row.index] || []).filter((claim) => claim.status === "Fact" && claim.claim).map((claim) => `${claim.verdict || "Under review"}: ${claim.claim}`);
      const text = [row.text.trim(), ...claimLines].join("\n");
      return `${index + 1}\n${formatTime(start)} --> ${formatTime(end)}\n${text}`;
    });
    if (!entries.length) return;
    const blob = new Blob(["\uFEFF", entries.join("\n\n") + "\n"], { type: "text/plain;charset=utf-8" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `${(file?.name || "factlens-video").replace(/\.[^.]+$/, "")}-factlens-captions.srt`;
    link.click();
    URL.revokeObjectURL(link.href);
  };

  const live = phase === "uploading" || phase === "running";

  return (
    <div className="fl-page-enter fl-live-page relative min-h-screen overflow-x-clip px-4 sm:px-8 py-6" style={{ backgroundColor: C.paper, fontFamily: BODY }}>
      {CursorPixelGrid && <CursorPixelGrid palette="warm" clipSelector=".fl-video-chapters" />}
      <div className="fl-backdrop" aria-hidden="true" />
      <div className="pointer-events-none absolute inset-0 overflow-hidden" aria-hidden="true">
        <div className="fl-orb fl-orb-a" />
        <div className="fl-orb fl-orb-b" />
      </div>

      <div className="relative w-full max-w-none px-1 sm:px-3 xl:px-5">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4 fl-fade-up">
          <div className="fl-video-title">
            <div className="fl-video-title-kicker inline-flex items-center gap-2 px-2.5 py-1 rounded-full text-[11px] font-bold mb-2" style={{ backgroundColor: C.brandSoft, color: C.brandInk, fontFamily: MONO }}>
              <Activity className="w-3 h-3" /> YOUR QUESTION, PLAYING OUT LOUD
            </div>
            <h1 style={{ color: C.ink, fontFamily: DISPLAY, fontWeight: 750, letterSpacing: "-0.03em", lineHeight: 1.05, fontSize: "clamp(1.7rem, 3.4vw, 2.4rem)" }}>
              Hear the claim. Check the context.
            </h1>
            <p className="fl-video-title-sub">Bring the clip that made you pause. Follow its words, factual claims, and evidence, moment by moment.</p>
          </div>
          <div className="flex items-center gap-2.5">
            <PresentationToggle />
            <ThemeToggle />
            <button type="button" onClick={onBack} className="fl-btn px-3 py-2 text-sm font-semibold">
              <ArrowLeft className="w-4 h-4" /> Back
            </button>
          </div>
        </div>

        <div className="fl-investigation-chapters fl-video-chapters" aria-label="Video review progress">
          <span className={phase !== "idle" ? "is-complete" : "is-current"}><b>01</b> ADD A VIDEO</span><i className={phase !== "idle" ? "is-complete" : ""} />
          <span className={phase === "uploading" || phase === "running" ? "is-current" : phase === "done" ? "is-complete" : ""}><b>02</b> HEAR WORDS + CLAIMS</span><i className={phase === "done" ? "is-complete" : ""} />
          <span className={phase === "done" ? "is-complete" : phase === "running" ? "is-current" : ""}><b>03</b> CHECK FACTS + CONTEXT</span>
        </div>
        <p className="fl-video-promise fl-fade-up" style={{ animationDelay: "0.06s" }}>
          FactLens checks spoken claims against sources. Finished transcripts can also be sent to the separate hate speech review.
        </p>

        <div className="fl-video-lens-paths" aria-label="Two separate review paths">
          <div><span className="fl-video-path-icon is-fact"><Database /></span><span><b>FACT CHECK</b><small>What do reliable sources say?</small></span></div>
          <i aria-hidden="true" />
          <div><span className="fl-video-path-icon is-language"><Languages /></span><span><b>HATE SPEECH REVIEW</b><small>Who could these words target?</small></span></div>
        </div>

        {mode === "stream" && (
          <div className="mb-5 fl-fade-up" style={{ animationDelay: "0.1s" }}>
            <PipelinePulse phase={phase} hearingCount={hearingCount} transcriptCount={transcriptCount} claimCount={claimUtterances} />
          </div>
        )}

        {phase === "done" && recapGroups.length > 0 && (
          <section className="fl-video-recap fl-fade-up" aria-label="Video review recap">
            <header className="fl-video-recap-head">
              <div><span>YOUR REVIEW RECAP</span><h2>Key moments, ready to revisit</h2><p>Choose a timestamp to replay the claim with its evidence beside the video.</p></div>
              <div className="fl-video-recap-total"><b>{uniqueClaims.length}</b><span>claims reviewed</span></div>
            </header>
            <div className="fl-video-recap-groups">
              {recapGroups.map(({ verdict, moments, count }) => {
                const style = VERDICT[verdict] || VERDICT["Not Enough Evidence"];
                return (
                  <section key={verdict} className="fl-video-recap-group" style={{ "--recap-tone": style.color, "--recap-soft": style.bg }}>
                    <header><span>{verdict === "Supported" ? "✓" : verdict === "Refuted" ? "!" : "?"}</span><b>{verdict}</b><small>{count} {count === 1 ? "claim" : "claims"}</small></header>
                    <div className="fl-video-recap-moments">
                      {moments.map(({ claim, time }, index) => (
                        <button type="button" key={`${time}-${index}`} onClick={() => seek(time)} className="fl-video-recap-moment">
                          <span className="fl-video-recap-time">▶ {clock(time)}</span>
                          <b dir="auto">{claim.claim}</b>
                          {claim.evidence && <span className="fl-video-recap-evidence">{claim.evidence}</span>}
                          <small>{claim.source || "Evidence source unavailable"}{claim.confidence != null ? ` · ${claim.confidence}% model confidence` : ""}</small>
                        </button>
                      ))}
                    </div>
                    {count > moments.length && <p className="fl-video-recap-more">Showing {moments.length} of {count} moments. The full transcript remains below.</p>}
                  </section>
                );
              })}
            </div>
          </section>
        )}

        {phase === "done" && transcriptForLanguageReview && (
          <section className="fl-video-language-handoff" aria-label="Continue to hate speech review">
            <span className="fl-video-handoff-icon"><Languages /></span>
            <div><span>NEXT LENS · SEPARATE REVIEW</span><h2>Was a phrase harmful, not just inaccurate?</h2><p>Send the transcript to FactLens language review to inspect potentially harmful wording and its context.</p></div>
            <button type="button" onClick={() => onReviewLanguage?.(transcriptForLanguageReview)}><span>Review language</span><ArrowRight /></button>
          </section>
        )}

        {repeatGroups.length > 0 && (
          <section className="fl-repeat-tracker fl-fade-up" aria-label="Repeated claim tracker">
            <header className="fl-repeat-tracker-head"><div><span>REPEATED CLAIMS</span><h2>Same claim, multiple moments</h2><p>Matching claim text is grouped across the video. Select a time to compare what was said and how it was checked.</p></div><b>{repeatGroups.length} {repeatGroups.length === 1 ? "claim repeated" : "claims repeated"}</b></header>
            <div className="fl-repeat-groups">
              {repeatGroups.map((group, groupIndex) => {
                const verdictTrail = [...new Set(group.occurrences.map((item) => item.verdict).filter(Boolean))];
                const changed = verdictTrail.length > 1;
                const consistent = verdictTrail.length === 1;
                return (
                  <article className="fl-repeat-group" key={`${group.text}-${groupIndex}`}>
                    <div className="fl-repeat-claim"><span>CLAIM {String(groupIndex + 1).padStart(2, "0")}</span><p dir="auto">{group.text}</p></div>
                    <div className={`fl-repeat-consistency ${changed ? "is-changed" : consistent ? "is-consistent" : ""}`}>
                      <span>{changed ? "VERDICT CHANGED" : consistent ? "VERDICT CONSISTENT" : "CHECKING"}</span>
                      <b>{verdictTrail.length ? verdictTrail.join("  →  ") : "Awaiting verdict"}</b>
                    </div>
                    <div className="fl-repeat-occurrences">
                      {group.occurrences.map((item, occurrenceIndex) => {
                        const verdictStyle = VERDICT[item.verdict] || { color: C.inkFaint, bg: C.paperSoft };
                        return (
                          <button type="button" key={`${item.rowIndex}-${occurrenceIndex}`} onClick={() => seek(item.time)} className="fl-repeat-occurrence">
                            <span className="fl-repeat-time">▶ {clock(item.time)}</span>
                            <span className="fl-repeat-occurrence-result" style={{ color: verdictStyle.color, backgroundColor: verdictStyle.bg }}>{item.verdict || "Reviewing"}</span>
                            {item.source && <small>{item.source}</small>}
                          </button>
                        );
                      })}
                    </div>
                  </article>
                );
              })}
            </div>
          </section>
        )}

        <div className="grid lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] gap-6 items-start">
          <div className="lg:sticky lg:top-4 fl-fade-up" style={{ animationDelay: "0.12s" }}>
            <div className="fl-card overflow-hidden" style={{ borderRadius: 18 }}>
              {videoUrl ? (
                <div className="relative bg-black fl-video-screen">
                  <video
                    ref={videoRef}
                    src={videoUrl}
                    controls
                    className="w-full bg-black"
                    style={{ maxHeight: "58vh", objectFit: "contain" }}
                    onLoadedMetadata={(e) => setVideoDuration(Number.isFinite(e.currentTarget.duration) ? e.currentTarget.duration : 0)}
                    onTimeUpdate={onVideoTime}
                    onSeeked={(e) => setPlayhead(e.currentTarget.currentTime)}
                  />
                  {live && mode === "stream" && (
                    <div className="absolute top-3 left-3 inline-flex items-center gap-2 px-2.5 py-1 rounded-full text-[11px] font-bold" style={{ backgroundColor: "rgba(8,11,9,0.72)", color: "#fff", fontFamily: MONO }}>
                      <span className="w-1.5 h-1.5 rounded-full fl-blink" style={{ backgroundColor: waitingOnPipeline ? "#e9c46a" : "#ff6b81" }} />
                      {waitingOnPipeline ? "WAITING ON ASR" : phase === "running" && progress?.duration && playhead >= progress.duration - 0.4 ? "CHECKING" : "LIVE PIPELINE"}
                      <WaveBars active />
                    </div>
                  )}
                  {contextLoop && <div className="fl-context-loop-chip"><span className="fl-case-live-dot" /><b>CONTEXT REPLAY</b><span>{clock(contextLoop.start)} to {clock(contextLoop.end)}</span><button type="button" onClick={stopContextLoop} aria-label="Stop context replay"><X className="w-3.5 h-3.5" /></button></div>}
                  {langBadge && (
                    <div className="absolute top-3 right-3 px-2.5 py-1 rounded-full text-[11px] font-bold" style={{ backgroundColor: "rgba(8,11,9,0.72)", color: "#fff", fontFamily: MONO }}>
                      {langBadge === "en" ? "EN" : langBadge === "ur" ? "UR" : String(langBadge).toUpperCase()}
                    </div>
                  )}
                  {activeLine?.ready && activeSpoken && (
                    <div key={`${currentIndex}-${activeClaim?.verdict || "checking"}`} className="fl-live-verdict-overlay" aria-live="polite">
                      <span className="fl-live-verdict-beam" aria-hidden="true" />
                      <div className="fl-live-verdict-top"><span className="fl-case-live-dot" /><b>{!activeClaim ? (activeWaitLabel ? "SENTENCE CONTINUES" : "CHECKING") : activeClaim.status === "Fact" ? "LIVE CLAIM REVIEW" : "NOT FACT CHECKED"}</b><span>{clock(activeLine.t0)} · {String(currentIndex + 1).padStart(2, "0")}</span></div>
                      <p dir="auto" style={{ opacity: 0.8, fontSize: "0.85em" }}>{activeSpoken}</p>
                      {activeClaim && activeClaim.claim !== activeLine.text && <p dir="auto">{activeClaim.claim}</p>}
                      <div className="fl-live-verdict-bottom">
                        {activeClaim ? (
                          <span style={{ color: activeClaim.status === "Fact" ? (VERDICT[activeClaim.verdict] || VERDICT["Not Enough Evidence"]).color : C.inkSoft, backgroundColor: activeClaim.status === "Fact" ? (VERDICT[activeClaim.verdict] || VERDICT["Not Enough Evidence"]).bg : C.paperSoft }}>
                            {activeClaim.verdict || statusLabel(activeClaim.status)}
                          </span>
                        ) : (
                          <span style={{ color: C.inkSoft, backgroundColor: C.paperSoft }}>{activeWaitLabel || "Checking…"}</span>
                        )}
                        {activeClaim?.status === "Fact" && activeClaim.confidence != null && <small>{activeClaim.confidence}% model confidence</small>}
                        {activeClaim?.status === "Fact" && activeClaim.evidence && <small className="fl-live-overlay-source">Evidence found</small>}
                        {activeClaims.length > 1 && <small>claim {activeClaims.indexOf(activeClaim) + 1} of {activeClaims.length} in this line</small>}
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <label className="fl-video-drop fl-video-drop-story flex flex-col items-center justify-center text-sm cursor-pointer group" style={{ color: C.inkFaint }}>
                  <span className="fl-video-drop-orbit" aria-hidden="true"><i /><i /><b><Upload /></b></span>
                  <span className="fl-video-drop-kicker">START WITH THE MOMENT</span>
                  <strong>A clip made you pause?</strong>
                  <span className="fl-video-drop-copy">Bring it in. Follow what was said, then see which claims have evidence.</span>
                  <span className="fl-video-drop-action"><Upload /> Choose a video <small>or drop it anywhere in this field</small></span>
                  <span className="fl-video-wave" aria-hidden="true">{Array.from({ length: 27 }, (_, index) => <i key={index} style={{ "--wave-index": index, height: `${4 + (index % 6) * 2}px` }} />)}</span>
                  <input type="file" accept="video/*,audio/*" className="hidden" onChange={pick} />
                </label>
              )}
              {videoUrl && videoDuration > 0 && verdictMarkers.length > 0 && (
                <div className="fl-verdict-rail-wrap" aria-label="Video verdict timeline">
                  <div className="fl-verdict-rail-head"><span>VERDICT TIMELINE</span><span>{verdictMarkers.length} checked moments</span></div>
                  <div className="fl-verdict-rail" role="group" aria-label="Jump to a checked moment">
                    <span className="fl-verdict-rail-progress" style={{ width: `${Math.min(100, (playhead / videoDuration) * 100)}%` }} />
                    {verdictMarkers.map(({ index, time, claim }) => {
                      const tone = (VERDICT[claim.verdict] || VERDICT["Not Enough Evidence"]).color;
                      return <button key={index} type="button" className={`fl-verdict-marker ${index === currentIndex ? "is-current" : ""}`} style={{ left: `${Math.min(100, Math.max(0, (time / videoDuration) * 100))}%`, "--marker-tone": tone }} onClick={() => seek(time)} title={`${clock(time)} · ${claim.verdict || "Review"}`} aria-label={`Jump to ${clock(time)}, ${claim.verdict || "review"}`} />;
                    })}
                  </div>
                  <p>Each marker is a checked speech moment. Select one to review its claim.</p>
                </div>
              )}
              <div className="flex flex-wrap items-center gap-2.5 p-3" style={{ borderTop: `1px solid ${C.line}` }}>
                {file && <label className="fl-btn cursor-pointer px-3 py-1.5 text-sm font-semibold">
                  Change video
                  <input type="file" accept="video/*,audio/*" className="hidden" onChange={pick} disabled={live} />
                </label>}
                <select
                  className="fl-select"
                  value={language}
                  disabled={live}
                  onChange={(e) => setLanguage(e.target.value)}
                  title="Speech language"
                >
                  <option value="auto">Auto language</option>
                  <option value="en">English</option>
                  <option value="ur">Urdu</option>
                </select>
                {live ? (
                  <button onClick={stop} className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-semibold" style={{ border: `1px solid ${C.refuted}`, color: C.refuted, backgroundColor: C.refutedSoft }}>
                    <Square className="w-3.5 h-3.5" /> Stop
                  </button>
                ) : (
                  <button onClick={start} disabled={!file} className="fl-btn-primary fl-shine-btn px-3.5 py-1.5 text-sm font-semibold">
                    <Sparkles className="w-3.5 h-3.5" /> Check video
                  </button>
                )}
                <span className="text-xs truncate" style={{ color: C.inkFaint, fontFamily: MONO }}>{file ? file.name : ""}</span>
                <button type="button" onClick={openBookmarkComposer} disabled={!videoUrl} className="fl-bookmark-trigger"><BookmarkPlus className="w-4 h-4" /> Bookmark moment</button>
              </div>
            </div>

            {bookmarkContext && (
              <section className="fl-bookmark-composer" aria-label="Add a review bookmark">
                <header><div><span>BOOKMARK {clock(bookmarkContext.time)}</span><b>Add a note to this moment</b></div><button type="button" onClick={() => setBookmarkContext(null)} aria-label="Close bookmark editor"><X className="w-4 h-4" /></button></header>
                {bookmarkContext.claim && <p dir="auto">{bookmarkContext.claim}</p>}
                <div className="fl-bookmark-context">{bookmarkContext.verdict && <b>{bookmarkContext.verdict}</b>}{bookmarkContext.source && <span>{bookmarkContext.source}</span>}{bookmarkContext.evidence && <small>{bookmarkContext.evidence}</small>}</div>
                <textarea value={bookmarkNote} onChange={(event) => setBookmarkNote(event.target.value)} maxLength={500} rows={2} placeholder="What should you remember about this moment?" aria-label="Bookmark note" />
                <footer><span>{bookmarkNote.trim().length}/500</span><button type="button" disabled={!bookmarkNote.trim()} onClick={saveBookmark}>Save bookmark</button></footer>
              </section>
            )}

            {bookmarks.length > 0 && (
              <section className="fl-bookmark-list" aria-label="Saved video bookmarks">
                <header><div><span>REVIEW BOOKMARKS</span><b>{bookmarks.length} saved moments</b></div><div className="fl-bookmark-actions"><button type="button" onClick={exportBookmarkPdf} title="Opens print dialog. Choose Save as PDF"><Printer className="w-4 h-4" /> PDF storyboard</button><button type="button" onClick={exportBookmarks}><Download className="w-4 h-4" /> Export JSON</button></div></header>
                <div className="fl-bookmark-items">
                  {bookmarks.map((bookmark) => {
                    const verdictStyle = VERDICT[bookmark.verdict] || { color: C.inkFaint, bg: C.paperSoft };
                    return (
                        <article key={bookmark.id} className="fl-bookmark-item">
                          <button type="button" className="fl-bookmark-thumb" onClick={() => seek(bookmark.time)} aria-label={`Replay bookmarked moment at ${clock(bookmark.time)}`}>
                            {bookmark.frame ? <img src={bookmark.frame} alt={`Video still at ${clock(bookmark.time)}`} /> : <span><Activity className="w-5 h-5" />Frame unavailable</span>}
                            <i>▶ {clock(bookmark.time)}</i>
                          </button>
                          <div className="fl-bookmark-copy"><button type="button" className="fl-bookmark-jump" onClick={() => seek(bookmark.time)}><b dir="auto">{bookmark.claim || "Video moment"}</b><p>{bookmark.note}</p></button><div className="fl-bookmark-item-meta">{bookmark.verdict && <span style={{ color: verdictStyle.color, backgroundColor: verdictStyle.bg }}>{bookmark.verdict}</span>}{bookmark.source && <small>{bookmark.source}</small>}{bookmark.evidence && <small>{bookmark.evidence}</small>}</div></div>
                          <button type="button" className="fl-bookmark-delete" onClick={() => setBookmarks((previous) => previous.filter((item) => item.id !== bookmark.id))} aria-label="Delete bookmark"><Trash2 className="w-4 h-4" /></button>
                      </article>
                    );
                  })}
                </div>
              </section>
            )}

            <div className="mt-3 text-sm flex items-center gap-2" style={{ color: C.inkSoft }}>
              {live && <Loader2 className="w-4 h-4 animate-spin" />}
              <span>{message}</span>
              {live && <span className="text-xs" style={{ color: C.inkFaint, fontFamily: MONO }}>· {clock(elapsed)}</span>}
            </div>
            {checkMessage && phase === "running" && (
              <div className="mt-1 text-xs flex items-center gap-1.5" style={{ color: C.supported, fontFamily: MONO }}>
                <ShieldCheck className="w-3.5 h-3.5" /> {checkMessage}
              </div>
            )}
            {progress && progress.duration ? (
              <div className="mt-3">
                <div className="h-2.5 rounded-full overflow-hidden" style={{ backgroundColor: C.paperDeep }}>
                  <div
                    className="h-full rounded-full relative overflow-hidden"
                    style={{
                      width: `${Math.min(100, (progress.seconds_processed / progress.duration) * 100)}%`,
                      background: "linear-gradient(90deg, var(--fl-btn-a), var(--fl-btn-b))",
                      transition: "width 0.4s ease",
                    }}
                  >
                    <span className="fl-shimmer-bar absolute inset-0" />
                  </div>
                </div>
                <div className="text-xs mt-1.5" style={{ color: C.inkFaint, fontFamily: MONO }}>
                  {mode === "file" ? "checked" : "pipeline at"} {clock(mode === "file" ? (progress.seconds_processed || 0) : pipelineTime)} / {clock(progress.duration)} · {progress.done}
                  {progress.total ? `/${progress.total}` : ""} sentences
                </div>
              </div>
            ) : null}
            {problems.length > 0 && <div className="mt-2 text-xs" style={{ color: C.refuted }}>{problems.length} problem(s): {problems[problems.length - 1]}</div>}
          </div>

          <div className="fl-fade-up" style={{ animationDelay: "0.16s" }}>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
              <div className="flex items-center gap-3 text-xs" style={{ fontFamily: MONO, color: C.inkSoft }}>
                <span className="fl-video-stat"><b>{transcriptCount}</b> lines</span>
                {tally.map(([name, count]) => (
                  <span key={name} className="fl-video-stat" style={{ color: VERDICT[name].color }}><b>{count}</b> {name === "Not Enough Evidence" ? "unclear" : name.toLowerCase()}</span>
                ))}
              </div>
              <div className="flex flex-wrap items-center gap-3 text-xs" style={{ color: C.inkSoft }}>
                <label className="flex items-center gap-1.5" title="Write each line in time with the video">
                  <input type="checkbox" checked={syncWithVideo} onChange={(e) => setSyncWithVideo(e.target.checked)} /> Write with video
                </label>
                <label className="flex items-center gap-1.5" title="Pause playback if transcription falls behind">
                  <input type="checkbox" checked={paceVideo} onChange={(e) => setPaceVideo(e.target.checked)} /> Hold if behind
                </label>
                <label className="fl-video-option" title="Pause when a spoken claim is marked refuted">
                  <input type="checkbox" checked={pauseOnRefuted} onChange={(e) => setPauseOnRefuted(e.target.checked)} /> Pause on refuted
                </label>
                <label className="flex items-center gap-1.5"><input type="checkbox" checked={follow} onChange={(e) => setFollow(e.target.checked)} /> Follow</label>
                <button onClick={downloadSrt} disabled={transcriptCount === 0} className="fl-btn px-2.5 py-1 text-xs font-semibold disabled:opacity-40" title="Download timed captions with claim verdicts"><FileText className="w-3.5 h-3.5" /> SRT captions</button>
                <button onClick={download} disabled={transcriptCount === 0} className="fl-btn px-2.5 py-1 text-xs font-semibold disabled:opacity-40"><Download className="w-3.5 h-3.5" /> JSON report</button>
              </div>
            </div>

            <div className="fl-transcript-tools mb-3">
              <label className="fl-transcript-search">
                <Search className="w-4 h-4 shrink-0" aria-hidden="true" />
                <input value={transcriptSearch} onChange={(event) => setTranscriptSearch(event.target.value)} placeholder="Search transcript or claims" aria-label="Search transcript or claims" />
                {transcriptSearch && <button type="button" onClick={() => setTranscriptSearch("")} aria-label="Clear search"><X className="w-3.5 h-3.5" /></button>}
              </label>
              <select className="fl-select fl-verdict-select" value={verdictFilter} onChange={(event) => setVerdictFilter(event.target.value)} aria-label="Filter transcript by verdict">
                <option value="all">All verdicts</option>
                <option value="Supported">Supported</option>
                <option value="Refuted">Refuted</option>
                <option value="Not Enough Evidence">Unclear</option>
              </select>
            </div>

            <div
              ref={listRef}
              className="relative rounded-2xl p-3 space-y-3 overflow-y-auto fl-scrollbar"
              style={{ border: `1px solid ${C.line}`, backgroundColor: C.paperSoft, maxHeight: "72vh", minHeight: "16rem" }}
            >
              {filteredVisible.length === 0 && (
                <div className="text-sm py-12 text-center" style={{ color: C.inkFaint }}>
                  {visible.length > 0 && (transcriptSearch || verdictFilter !== "all")
                    ? "No transcript lines match these filters."
                    : rows.length > 0
                    ? "The video is playing. This line appears when the speaker reaches it."
                    : (
                      <div className="fl-video-empty-state">
                        <span className="fl-video-empty-signal"><AudioLines /></span>
                        <span className="fl-video-empty-kicker">THE WORDS WILL APPEAR HERE</span>
                        <h2>Your question starts in the audio.</h2>
                        <p>When playback begins, speech becomes timed transcript lines. Checkable claims then receive their own evidence trail.</p>
                        <div className="fl-video-empty-flow"><span><b>01</b> HEAR</span><i /><span><b>02</b> TRANSCRIBE</span><i /><span><b>03</b> VERIFY</span></div>
                      </div>
                    )}
                </div>
              )}
              {filteredVisible.map((row) => {
                const rowClaims = claims[row.index] || [];
                const active = row.index === currentIndex;
                const ready = Boolean(row.ready || row.text != null);
                const rtl = looksUrdu(row.text) || row.language === "ur";
                const shown = ready ? writtenSoFar(row.text, row.t0, row.t1, playhead, syncWithVideo) : "";
                const stillWriting = ready && syncWithVideo && shown.length < (row.text || "").length;
                const lineDone = ready && !stillWriting;
                return (
                  <div
                    key={row.index}
                    ref={(node) => { rowRefs.current[row.index] = node; }}
                    className={`rounded-xl p-3 ${ready ? "fl-rise" : "fl-fade-up"}`}
                    style={{
                      backgroundColor: C.paperRaised,
                      border: `1px solid ${active ? C.brand : C.line}`,
                      boxShadow: active ? `0 0 0 3px ${C.brandSoft}` : "none",
                      transition: "border-color 0.2s ease, box-shadow 0.2s ease",
                    }}
                  >
                    <div className="flex items-start gap-3">
                      <button onClick={() => seek(row.t0)} className="shrink-0 text-xs font-bold underline" style={{ fontFamily: MONO, color: C.info }} title="Jump to this moment">
                        {clock(row.t0)}
                      </button>
                      <div className="min-w-0 flex-1">
                        {ready ? (
                          <>
                            <div className="text-base leading-relaxed" dir={rtl ? "rtl" : "ltr"} style={{ color: C.ink }}>
                              {shown || (stillWriting ? "" : row.dropped ? "(music or unclear audio, skipped)" : "(no speech recognised)")}
                              {stillWriting && <span className="fl-blink" style={{ color: C.brand }}> ▍</span>}
                            </div>
                            {lineDone && row.uncertain && <div className="text-xs mt-1" style={{ color: C.warn }}>Uncertain transcript. Names or numbers may be wrong.</div>}
                            {lineDone && rowClaims[0]?.translation && rowClaims[0].translation !== row.text && (
                              <div className="text-xs mt-1" style={{ color: C.inkFaint }}>{rowClaims[0].translation}</div>
                            )}
                          </>
                        ) : (
                          <div className="flex items-center gap-2 text-sm" style={{ color: C.inkFaint }}>
                            <Loader2 className="w-3.5 h-3.5 animate-spin" />
                            Speech heard · transcribing…
                            <WaveBars active />
                          </div>
                        )}
                      </div>
                    </div>
                    <div className="mt-2 space-y-1.5">
                      {lineDone && rowClaims.map((claim, position) => <ClaimRow key={position} claim={claim} onReplayContext={videoUrl ? () => replayContext(row.t0, row.t1) : null} />)}
                      {lineDone && rowClaims.length === 0 && row.text && lineWaitLabel(row.index) && (
                        <div className="text-xs" style={{ color: C.inkFaint }}>{lineWaitLabel(row.index)}</div>
                      )}
                      {lineDone && rowClaims.length === 0 && row.text && phase === "running" && !lineWaitLabel(row.index) && (
                        <div className="text-xs flex items-center gap-1.5" style={{ color: C.inkFaint }}>
                          <Loader2 className="w-3 h-3 animate-spin" /> checking the closest evidence match…
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
            {waiting > 0 && <div className="text-xs mt-2" style={{ color: C.inkFaint }}>{waiting} more sentence(s) will appear as the video plays.</div>}
          </div>
        </div>

        <p className="mt-10 text-center text-xs" style={{ color: C.inkFaint, fontFamily: MONO }}>Team FactLens · live verification pipeline</p>
      </div>
    </div>
  );
}
