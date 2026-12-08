import { useState, useEffect, useRef, useCallback, useId, lazy, Suspense } from "react";
import { createPortal, flushSync } from "react-dom";
import LiveFactCheck from "./LiveFactCheck.jsx";
import ThemeToggle from "./ThemeToggle.jsx";
import PresentationToggle from "./PresentationToggle.jsx";
import SharedWorkspace from "./SharedWorkspace.jsx";
const FactLensWorld = lazy(() => import("./FactLensWorld.jsx"));
const EvidenceJourney = lazy(() => import("./EvidenceJourney.jsx"));
import { C, DISPLAY, BODY, MONO, getTheme, setTheme, useTheme } from "./theme.js";
import {
  ChevronDown, ChevronRight, X, Play,
  CheckCircle2, XCircle, HelpCircle, ArrowLeft, Loader2,
  FileText, AlertTriangle, Globe2, Database, ArrowUpRight, Sparkles,
  ArrowRight, Settings2, Link2, RefreshCw, MessageSquare, Copy, Check,
  Command, Mic, Upload, Volume2, Square, Languages, Circle, MinusCircle,
  Landmark, FlaskConical, Syringe, Plus, ExternalLink, ShieldCheck,
  Bookmark, FolderOpen, Trash2, Search, Printer, Network, Activity, UsersRound, Radio,
} from "lucide-react";

// ---------------------------------------------------------------------------
// VISUAL SYSTEM
// Colours, fonts and both themes (light + dark) live in theme.js and index.css.
// Every colour used below is a CSS variable (C.paper, C.brand, ...), so the
// whole interface follows the active theme without any per-component logic.
// ---------------------------------------------------------------------------

const EXAMPLES = [
  { id: "eiffel", kind: "factcheck", label: "Historic / Landmark", sub: "FEVER benchmark evidence match", text: "The Eiffel Tower was completed in 1889." },
  { id: "coref", kind: "factcheck", label: "Pronoun resolution", sub: "fastcoref resolves pronouns across sentences", text: "The COVID 19 vaccine received official authorization. It was evaluated in randomized clinical trials." },
  { id: "urdu", kind: "factcheck", label: "اردو ان پٹ (Urdu Claim)", sub: "Bilingual auto translation and verification", text: "پیرس فرانس کا دارالحکومت ہے۔" },
  { id: "opinion", kind: "factcheck", label: "Subjective opinion", sub: "spaCy fact vs opinion filtering", text: "I think this is the most wonderful restaurant in the city." },
  { id: "science", kind: "factcheck", label: "Scientific fact", sub: "SciFact physical science match", text: "Water boils at 100 degrees Celsius at standard atmospheric pressure." },
  { id: "vaccine", kind: "factcheck", label: "Refuted medical claim", sub: "SciFact clinical evidence match", text: "The COVID 19 vaccine causes infertility in most patients." },
];

const STORY_WALKTHROUGHS = [
  { verdict: "Supported", label: "Supported", text: "The Eiffel Tower was completed in 1889.", detail: "A historic fact with supporting evidence.", nextStep: "Open the evidence passage", source: "FEVER sample · historical claim", mood: "happy" },
  { verdict: "Refuted", label: "Refuted", text: "The COVID 19 vaccine causes infertility in most patients.", detail: "Clinical evidence does not support this causal claim.", nextStep: "Check the cited clinical evidence", source: "SciFact sample · medical claim", mood: "sad" },
  { verdict: "Mixed", label: "Mixed", text: "The Eiffel Tower was completed in 1889. The COVID 19 vaccine causes infertility in most patients.", detail: "One claim is supported and another is refuted.", nextStep: "Review claims one by one", source: "Two sample claims · combined result", mood: "surprised" },
  { verdict: "Not Enough Evidence", label: "Not Enough Evidence", text: "A newly announced phone this year shipped with a graphene based battery.", detail: "Available evidence is inconclusive.", nextStep: "Look for more reliable sources", source: "Local corpus sample · retry needed", mood: "uncertain" },
  { verdict: "Non-Checkable", label: "Non Checkable", text: "Urgent message.", detail: "Too brief to form a complete checkable assertion.", nextStep: "Add a complete factual statement", source: "Claim extraction · incomplete fragment", mood: "thinking" },
];

const HATE_STORY_EXAMPLES = [
  { text: "People from that country are all criminals and should be sent back.", target: "Nationality", cue: "Broad generalization" },
  { text: "Women are too emotional to lead important teams.", target: "Gender", cue: "Stereotyping" },
  { text: "People from that religion should not be welcome here.", target: "Religion", cue: "Group exclusion" },
  { text: "People with disabilities only hold everyone else back.", target: "Disability", cue: "Demeaning language" },
  { text: "Nobody from that community can be trusted.", target: "Community", cue: "Collective accusation" },
];

const SAVED_CASES_STORAGE_KEY = "factlens.savedCases.v1";
const SHARED_WORKSPACE_STORAGE_KEY = "factlens.sharedWorkspace.v1";
const API_BASE = import.meta.env.VITE_API_URL || (typeof window !== "undefined"
  ? `${window.location.protocol}//${window.location.hostname}:8000`
  : "http://localhost:8000");

function getInitialWorkspaceId() {
  if (typeof window === "undefined") return "";
  const fromUrl = new URLSearchParams(window.location.search).get("workspace");
  return fromUrl || "";
}

const MOCK_RESPONSES = {
  coref: {
    factCheck: {
      overallVerdict: "Supported", overallConfidence: 86, allOpinion: false, usedRetry: false, usedWikipediaFallback: false,
      corefResolutions: [{ from: "It", to: "The new vaccine" }],
      subClaims: [
        { text: "The new vaccine was approved last week.", status: "Fact", verdict: "Supported", confidence: 89, evidence: "Regulatory filing confirms authorization was granted on the stated date.", source: "SciFact" },
        { text: "It is being distributed nationwide.", resolvedText: "The new vaccine is being distributed nationwide.", status: "Fact", verdict: "Supported", confidence: 82, evidence: "Distribution announcements confirm a nationwide rollout following approval.", source: "SciFact" },
      ],
    },
    hateSpeech: { classification: "Normal", target: "None", cues: [], reason: "No targeted or dehumanizing language detected." },
  },
  vaccine: {
    factCheck: {
      overallVerdict: "Refuted", overallConfidence: 91, allOpinion: false, usedRetry: false, usedWikipediaFallback: false, corefResolutions: [],
      subClaims: [
        { text: "The new vaccine was approved last week.", status: "Fact", verdict: "Supported", confidence: 88, evidence: "Regulatory filing confirms authorization was granted on the stated date.", source: "SciFact" },
        { text: "The new vaccine causes infertility in most patients.", status: "Fact", note: "Causal and controversial, but still a checkable factual claim. Baseline decomposition does not treat it as opinion.", verdict: "Refuted", confidence: 94, evidence: "Clinical trial data shows no statistically significant link to fertility outcomes.", source: "SciFact" },
      ],
    },
    hateSpeech: { classification: "Normal", target: "None", cues: [], reason: "No targeted or dehumanizing language detected." },
  },
  mixedhate: {
    factCheck: {
      overallVerdict: "Supported", overallConfidence: 79, allOpinion: false, usedRetry: false, usedWikipediaFallback: false, corefResolutions: [],
      subClaims: [
        { text: "Refugees from that country arrived last year.", status: "Fact", verdict: "Supported", confidence: 79, evidence: "Immigration records confirm an increase in arrivals from that origin during the stated period.", source: "FEVER 2018" },
        { text: "They're all criminals who should be sent back.", status: "Fact", note: "Framed as a factual claim about a group, but it's an unsupported generalization rather than a checkable statistic.", verdict: "Refuted", confidence: 88, evidence: "No data supports criminality as characteristic of the group; crime rate studies show no such pattern.", source: "FEVER 2018" },
      ],
    },
    hateSpeech: { classification: "Hate", target: "Refugees from that country / national origin group", cues: ["that country", "all criminals", "sent back"], reason: "Generalizes an entire group as criminal and calls for their removal, a dehumanizing generalization plus an exclusionary call to action." },
  },
  opinion: {
    factCheck: { overallVerdict: "Not Applicable", overallConfidence: null, allOpinion: true, usedRetry: false, usedWikipediaFallback: false, corefResolutions: [], subClaims: [{ text: "I think the Eiffel Tower is beautiful.", status: "Opinion" }] },
    hateSpeech: { classification: "Normal", target: "None", cues: ["beautiful"], reason: "No targeted or dehumanizing language detected." },
  },
  mixed: {
    factCheck: {
      overallVerdict: "Supported", overallConfidence: 85, allOpinion: false, usedRetry: false, usedWikipediaFallback: false,
      corefResolutions: [{ from: "It", to: "The new iPhone" }],
      subClaims: [
        { text: "The new iPhone was released last month.", status: "Fact", verdict: "Supported", confidence: 85, evidence: "Product release announcements confirm the launch date.", source: "AVeriTeC 2024" },
        { text: "It's the most beautiful phone ever made.", status: "Opinion" },
      ],
    },
    hateSpeech: { classification: "Normal", target: "None", cues: ["most beautiful"], reason: "No targeted or dehumanizing language detected." },
  },
  retry: {
    factCheck: {
      overallVerdict: "Not Enough Evidence", overallConfidence: 54, allOpinion: false, usedRetry: true, usedWikipediaFallback: false, corefResolutions: [],
      subClaims: [{
        text: "A newly announced phone this year shipped with a graphene based battery.", status: "Fact", verdict: "Not Enough Evidence", confidence: 54,
        evidence: "Neither the initial search nor the one bounded retry over the fixed corpus could confirm this.", source: "Local corpus (retry)",
        searchTrail: [
          { label: "Initial evidence search (local corpus)", state: "done" },
          { label: "Evidence insufficient", state: "warn" },
          { label: "One bounded retry triggered", state: "done" },
          { label: "Still insufficient, reported as inconclusive", state: "warn" },
        ],
      }],
    },
    hateSpeech: { classification: "Normal", target: "None", cues: [], reason: "No targeted or dehumanizing language detected." },
  },
  wikipedia: {
    factCheck: {
      overallVerdict: "Supported", overallConfidence: 74, allOpinion: false, usedRetry: true, usedWikipediaFallback: true, corefResolutions: [],
      subClaims: [{
        text: "The newly launched OrbitPhone X shipped with a graphene based battery this year.", status: "Fact", verdict: "Supported", confidence: 74,
        evidence: "A Wikipedia article on the launch corroborates a graphene composite battery, after the local corpus and one retry returned nothing usable.", source: "Wikipedia (optional fallback preview)",
        searchTrail: [
          { label: "Initial evidence search (local corpus)", state: "done" },
          { label: "Evidence insufficient", state: "warn" },
          { label: "One bounded retry triggered", state: "done" },
          { label: "Local evidence remains insufficient", state: "warn" },
          { label: "Optional Wikipedia fallback preview", state: "info" },
          { label: "Wikipedia evidence retrieved", state: "done" },
        ],
      }],
    },
    hateSpeech: { classification: "Normal", target: "None", cues: [], reason: "No targeted or dehumanizing language detected." },
  },
  pride: {
    factCheck: { overallVerdict: "Not Applicable", overallConfidence: null, allOpinion: false, usedRetry: false, usedWikipediaFallback: false, corefResolutions: [], subClaims: [] },
    hateSpeech: { classification: "Normal", target: "None", cues: ["proud", "celebrating Pride", "with my friends"], reason: "Identity is mentioned in a self affirming, non targeting context. FactLens reads the surrounding context rather than treating the identity term itself as hate speech." },
  },
  targeted: {
    factCheck: { overallVerdict: "Not Applicable", overallConfidence: null, allOpinion: false, usedRetry: false, usedWikipediaFallback: false, corefResolutions: [], subClaims: [] },
    hateSpeech: { classification: "Hate", target: "People from that country / national origin group", cues: ["that country", "all criminals"], reason: "Generalizes an entire group as criminal and calls for their removal, a dehumanizing generalization plus an exclusionary call to action." },
  },
  urdu: {
    isLiveBackend: false,
    language: "ur",
    originalTextEn: "Paris is the capital of France.",
    factCheck: {
      overallVerdict: "Supported",
      overallVerdictUr: "تصدیق شدہ",
      overallConfidence: 94,
      allOpinion: false,
      language: "ur",
      originalTextEn: "Paris is the capital of France.",
      usedRetry: false,
      usedWikipediaFallback: false,
      corefResolutions: [],
      subClaims: [
        {
          text: "پیرس فرانس کا دارالحکومت ہے۔",
          textEn: "Paris is the capital of France.",
          textUr: "پیرس فرانس کا دارالحکومت ہے۔",
          status: "Fact",
          statusUr: "حقیقی دعویٰ",
          verdict: "Supported",
          verdictUr: "تصدیق شدہ",
          confidence: 94,
          evidence: "پیرس فرانس کا دارالحکومت اور سب سے بڑا شہر ہے۔",
          evidenceEn: "Paris is the capital and most populous city of France.",
          source: "Unified Benchmark Corpus (FEVER)",
        },
      ],
    },
    hateSpeech: { classification: "Normal", target: "None", cues: [], reason: "کوئی توہین آمیز مواد نہیں پایا گیا۔" },
  },
};

function mockAnalyze(text) {
  const trimmed = text.trim();
  const lower = trimmed.toLowerCase();
  let hash = 0;
  for (let i = 0; i < trimmed.length; i++) hash = (hash * 31 + trimmed.charCodeAt(i)) >>> 0;

  const opinionPattern = /\b(is|are|was|were)\s+(bad|evil|stupid|ugly|dumb|awesome|amazing|beautiful|gorgeous|hideous|disgusting|terrible|horrible|wonderful|fantastic|excellent|great|awful|pathetic|worthless|ridiculous|useless|brilliant|perfect|the best|the worst|a genius|an idiot|a fool|a moron|a liar|a loser|a coward|a jerk|a disgrace)\b/i;
  const opinionLeadIn = /^(i\s+(think|believe|feel|guess|suppose|assume|reckon|personally\s+think)\b|in\s+my\s+opinion\b|in\s+my\s+view\b|from\s+my\s+perspective\b|personally\b|as\s+far\s+as\s+i'?m\s+concerned\b)/i;
  const verdicts = ["Supported", "Refuted", "Not Enough Evidence"];
  const usedRetry = hash % 5 === 0;
  const sentences = trimmed.split(/(?<=[.!?])\s+/).filter((s) => s.trim().length > 0);
  const sentenceList = sentences.length ? sentences : [trimmed];

  const corefResolutions = [];
  if (sentenceList.length > 1 && /\b(it|its|they|their|this|these)\b/i.test(sentenceList.slice(1).join(" "))) {
    const guess = sentenceList[0].split(" ").slice(0, 4).join(" ").replace(/[.,]$/, "");
    corefResolutions.push({ from: "It", to: `${guess}\u2026` });
  }

  const subClaims = sentenceList.map((s, i) => {
    const sLower = s.trim().toLowerCase();
    const cleanTokens = sLower.replace(/[^a-z0-9\s]/g, " ").trim().split(/\s+/).filter(Boolean);
    if (cleanTokens.length < 3) {
      return { text: s, status: "Non-Checkable", reason: "Sentence fragment is too brief to form a complete checkable assertion" };
    }
    const funcWords = new Set(["i", "you", "he", "she", "it", "we", "they", "me", "him", "her", "us", "them", "my", "your", "his", "their", "our", "its", "am", "is", "are", "was", "were", "be", "been", "being", "have", "has", "had", "do", "does", "did", "a", "an", "the", "and", "or", "but", "so", "if", "then", "that", "this", "these", "those"]);
    if (cleanTokens.every((t) => funcWords.has(t))) {
      return { text: s, status: "Non-Checkable", reason: "Sentence lacks content words (nouns, adjectives, or verbs) to form a meaningful assertion" };
    }
    const isOpinion = opinionPattern.test(sLower) || opinionLeadIn.test(sLower);
    if (isOpinion) return { text: s, status: "Opinion", reason: "Exclamatory or subjective phrase expresses personal opinion" };

    const resolvedText = corefResolutions.length && /^(it|they|this|these)\b/i.test(s.trim())
      ? s.replace(/^(It|They|This|These)\b/i, corefResolutions[0].to.replace(/\u2026$/, ""))
      : undefined;

    const simBm25 = (14.2 + ((hash + i * 17) % 35) / 10).toFixed(3);
    const simEmb = (0.75 + ((hash + i * 11) % 20) / 100).toFixed(3);
    const claim = {
      text: s,
      status: "Fact",
      verdict: verdicts[(hash + i) % 3],
      confidence: 55 + ((hash + i * 13) % 40),
      evidence: "Retrieved passage overlaps with the claim's key terms and entities from benchmark corpus.",
      source: ["SciFact", "FEVER 2018", "AVeriTeC 2024", "FEVEROUS"][(hash + i) % 4],
      searchTrail: [
        { label: `BM25 keyword score: ${simBm25}`, state: "done" },
        { label: `Semantic embedding score: ${simEmb}`, state: "done" },
        { label: `Retrieved evidence verdict: ${verdicts[(hash + i) % 3]}`, state: verdicts[(hash + i) % 3] === "Supported" ? "done" : "warn" },
      ],
    };
    if (resolvedText) claim.resolvedText = resolvedText;
    return claim;
  });

  const facts = subClaims.filter((c) => c.status === "Fact");
  const allOpinion = subClaims.length > 0 && facts.length === 0;
  let overallVerdict = "Not Applicable";
  if (!allOpinion && facts.length > 0) {
    const supportedCount = facts.filter((c) => c.verdict === "Supported").length;
    const refutedCount = facts.filter((c) => c.verdict === "Refuted").length;
    const neeCount = facts.filter((c) => c.verdict === "Not Enough Evidence").length;
    if (supportedCount === facts.length) overallVerdict = "Supported";
    else if (refutedCount === facts.length) overallVerdict = "Refuted";
    else if (neeCount === facts.length) overallVerdict = "Not Enough Evidence";
    else overallVerdict = "Mixed";
  }

  const factCheck = allOpinion
    ? { overallVerdict: "Not Applicable", overallConfidence: null, allOpinion: true, usedRetry: false, usedWikipediaFallback: false, corefResolutions: [], subClaims }
    : { overallVerdict, overallConfidence: 55 + (hash % 40), allOpinion: false, usedRetry, usedWikipediaFallback: false, corefResolutions, subClaims };

  const hateWords = ["hate","despise","disgusting","filthy","worthless","pathetic","subhuman","animals","vermin","parasites","savages","monsters","scum","ban","should be removed","should be thrown out","get rid of them","drive them out","they don't belong here","should not be allowed","kill","murder","destroy them","wipe them out","eliminate them","attack them","hurt them","inferior","lesser","worth less","second class","not equal","criminals","thugs","terrorists","corrupt","dangerous","dirty","degenerate","all of them are","those people are","people like them","they are all","we don't want them"];
  const offensiveWords = ["stupid","idiot","moron","fool","dumb","ignorant","clueless","useless","worthless","pathetic","evil","disgusting","hideous","repulsive","awful","horrible","terrible","nasty","gross","ridiculous","brainless","brain-dead","dumbass","imbecile","idiotic","stupidest","incompetent","incapable","jerk","loser","liar","cheater","coward","scumbag","creep","weirdo","disgrace","shut up","get lost","go away","nobody likes you","you're a joke","what an idiot","you're useless","you're pathetic"];
  const matchedHate = hateWords.filter((w) => lower.includes(w));
  const matchedOffensive = offensiveWords.filter((w) => lower.includes(w));
  const isHate = matchedHate.length > 0;
  const isOffensive = !isHate && matchedOffensive.length > 0;

  let hateSpeech;
  if (isHate) hateSpeech = { classification: "Hate", target: "Unspecified group", cues: matchedHate, reason: "Contains language generalizing or dehumanizing a group, rather than describing an individual or a neutral fact." };
  else if (isOffensive) hateSpeech = { classification: "Offensive", target: "Individual (no protected group referenced)", cues: matchedOffensive, reason: "Contains an insult directed at a person, but does not target a protected characteristic or generalize about a group." };
  else hateSpeech = { classification: "Normal", target: "None", cues: [], reason: "No targeted or dehumanizing language detected." };

  return { factCheck, hateSpeech };
}

// ---------------------------------------------------------------------------
// SHARED BITS
// ---------------------------------------------------------------------------

const MAX_CHARS = 3000;
const INPUT_EXAMPLES = [
  "The Eiffel Tower was completed in 1889.",
  "Pakistan became independent in 1947.",
  "They are all criminals who should be sent back.",
];

function Field({ children }) {
  return <span className="text-xs font-medium" style={{ color: C.inkFaint, fontFamily: MONO }}>{children}</span>;
}

function LogoMark({ size = 32 }) {
  return (
    <span
      className="relative inline-grid place-items-center shrink-0"
      style={{
        width: size, height: size, borderRadius: "50%",
        background: "linear-gradient(160deg, var(--fl-btn-a), var(--fl-btn-b))",
        boxShadow: "inset 0 1px 0 rgba(255,255,255,0.4), inset 0 -1px 0 rgba(0,0,0,0.25), 0 6px 16px -6px rgba(0,0,0,0.6)",
      }}
    >
      <svg viewBox="0 0 32 32" width={size} height={size} fill="none" aria-hidden="true">
        <circle cx="14.5" cy="14.5" r="7" stroke="var(--fl-on-brand)" strokeWidth="2.6" />
        <path d="M11.4 14.8l2.5 2.5 4.6-5" stroke="var(--fl-on-brand)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M20 20l5.4 5.4" stroke="var(--fl-on-brand)" strokeWidth="2.8" strokeLinecap="round" />
      </svg>
    </span>
  );
}

function Logo({ onClick }) {
  const inner = (
    <>
      <LogoMark />
      <span className="fl-chrome-text" style={{ fontFamily: DISPLAY, fontWeight: 800, letterSpacing: "-0.02em", fontSize: "1.18rem", textTransform: "uppercase" }}>FactLens</span>
    </>
  );
  return onClick
    ? <button type="button" onClick={onClick} className="flex items-center gap-2.5" aria-label="FactLens, back to the start">{inner}</button>
    : <div className="flex items-center gap-2.5">{inner}</div>;
}

// Sticky top bar shared by secondary screens: logo on the left, screen actions on the right.
function TopBar({ onHome, children }) {
  return (
    <header className="fl-topbar">
      <div className="flex h-16 w-full items-center justify-between gap-3 px-5 sm:px-8 xl:px-12 2xl:px-16">
        <Logo onClick={onHome} />
        <div className="flex items-center gap-2.5">
          {children}
          <PresentationToggle />
          <ThemeToggle />
        </div>
      </div>
    </header>
  );
}

function Disclosure({ icon: Icon, title, subtitle, defaultOpen = false, children, accent = C.brand }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="fl-card overflow-hidden">
      <button type="button" onClick={() => setOpen((o) => !o)} aria-expanded={open} className="fl-disclosure w-full flex items-center justify-between gap-3 px-4 py-3.5 text-left">
        <div className="flex items-center gap-3 min-w-0">
          <span className="grid place-items-center w-8 h-8 rounded-lg shrink-0" style={{ backgroundColor: `color-mix(in srgb, ${accent} 14%, transparent)`, color: accent }}>
            <Icon className="w-4 h-4" />
          </span>
          <div className="min-w-0">
            <p className="text-sm font-semibold truncate" style={{ color: C.ink }}>{title}</p>
            {subtitle && <p className="text-xs truncate" style={{ color: C.inkFaint }}>{subtitle}</p>}
          </div>
        </div>
        <ChevronDown className="w-4 h-4 shrink-0" style={{ color: C.inkFaint, transform: open ? "rotate(0deg)" : "rotate(-90deg)", transition: "transform 0.2s ease" }} />
      </button>
      {open && <div className="fl-expand fl-disclosure-body px-4 pb-4 pt-4" style={{ borderTop: `1px solid ${C.line}` }}>{children}</div>}
    </div>
  );
}

const VERDICT_ICON = { Supported: CheckCircle2, Refuted: XCircle, "Not Enough Evidence": HelpCircle, "Not Applicable": HelpCircle, Mixed: AlertTriangle };
const VERDICT_TEXT_COLOR = { Supported: C.supported, Refuted: C.refuted, "Not Enough Evidence": C.warn, "Not Applicable": C.inkFaint, Mixed: C.mixed };
const VERDICT_SOFT = { Supported: C.supportedSoft, Refuted: C.refutedSoft, "Not Enough Evidence": C.warnSoft, Mixed: C.mixedSoft };
const displayVerdict = (verdict) => verdict === "Non-Checkable" ? "Non Checkable" : verdict;

const tint = (color, pct = 30) => `color-mix(in srgb, ${color} ${pct}%, transparent)`;

// The overall verdict: a glowing badge in the verdict's own colour.
function VerdictStamp({ verdict, verdictUr }) {
  const color = VERDICT_TEXT_COLOR[verdict] || C.inkFaint;
  const Icon = VERDICT_ICON[verdict] || HelpCircle;
  return (
    <div
      className="fl-land inline-flex items-center gap-2.5 rounded-xl px-4 py-2.5"
      style={{ color, backgroundColor: VERDICT_SOFT[verdict] || C.paperSoft, border: `1px solid ${tint(color, 42)}`, boxShadow: `0 0 30px -8px ${tint(color, 55)}` }}
    >
      <Icon className="w-5 h-5" strokeWidth={2.4} />
      <span style={{ fontFamily: DISPLAY, fontWeight: 700, fontSize: "1.2rem", letterSpacing: "-0.02em" }}>{verdictUr ? `${verdictUr} · ${displayVerdict(verdict)}` : displayVerdict(verdict)}</span>
    </div>
  );
}

function Pill({ color, bg, icon: Icon, children }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold" style={{ color, backgroundColor: bg, border: `1px solid ${tint(color, 26)}` }}>
      {Icon && <Icon className="w-3.5 h-3.5" />}
      {children}
    </span>
  );
}

function VerdictPill({ verdict, verdictUr }) {
  return (
    <Pill color={VERDICT_TEXT_COLOR[verdict] || C.inkFaint} bg={VERDICT_SOFT[verdict] || C.paperSoft} icon={VERDICT_ICON[verdict] || HelpCircle}>
      {verdictUr ? `${verdictUr} (${displayVerdict(verdict)})` : displayVerdict(verdict)}
    </Pill>
  );
}

function OpinionPill({ label = "Opinion" }) {
  return <Pill color={C.opinion} bg={C.opinionSoft} icon={MessageSquare}>{label}</Pill>;
}

function NonCheckablePill({ label = "Not Checkable" }) {
  return <Pill color={C.warn} bg={C.warnSoft} icon={HelpCircle}>{label}</Pill>;
}

// The pipeline, shown working on a sample claim. It plays once when the page opens and rests on the verdict.
// The tool names are the real stages FactLens runs (see the "Technical details" panel in a report).
const RUN_STEPS = [
  { label: "Resolve references", tool: "LingMessCoref" },
  { label: "Extract claims", tool: "spaCy" },
  { label: "Retrieve evidence", tool: "BM25 + bge base" },
  { label: "Verify with NLI", tool: "DeBERTa v3" },
];

const HERO_EXAMPLES = [
  {
    claim: "The Eiffel Tower was completed in 1889.",
    verdict: "Supported",
    source: "FEVER",
    confidence: "96%",
    receipt: "The tower was completed and opened in 1889, according to the benchmark record.",
    dir: "ltr",
  },
  {
    claim: "Refugees from that country are all criminals who should be sent back.",
    verdict: "Potential hate cues",
    source: "Context review",
    confidence: "Language review",
    receipt: "A group wide criminality claim and exclusionary wording are flagged for careful context review.",
    dir: "ltr",
    kind: "hate",
  },
  {
    claim: "The COVID 19 vaccine causes infertility in most patients.",
    verdict: "Refuted",
    source: "SciFact",
    confidence: "94%",
    receipt: "Large clinical studies report no significant link between vaccination and infertility.",
    dir: "ltr",
  },
  {
    claim: "پاکستان 1947 میں آزاد ہوا تھا۔",
    verdict: "Supported",
    source: "Urdu Corpus",
    confidence: "92%",
    receipt: "Pakistan gained independence in 1947. Urdu and English sources agree.",
    dir: "rtl",
  },
  {
    claim: "I think this is the best restaurant in the city.",
    verdict: "Opinion",
    source: "spaCy Filter",
    confidence: "Unavailable",
    receipt: "Personal preference is not a factual claim, so evidence retrieval is skipped.",
    dir: "ltr",
  },
];

function HeroRun() {
  const [exIdx, setExIdx] = useState(0);
  const [stepIdx, setStepIdx] = useState(0); // 0..3 running, 4 = verdict landed
  const [isVisible, setIsVisible] = useState(false);
  const worldRef = useRef(null);

  useEffect(() => {
    const world = worldRef.current;
    if (!world) return undefined;
    const observer = new IntersectionObserver(([entry]) => setIsVisible(Boolean(entry?.isIntersecting)), { threshold: 0.15 });
    observer.observe(world);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!isVisible) return undefined;
    const t = setInterval(() => {
      setStepIdx((prev) => {
        if (prev < 4) return prev + 1;
        setExIdx((idx) => (idx + 1) % HERO_EXAMPLES.length);
        return 0;
      });
    }, stepIdx === 4 ? 2200 : 620);
    return () => clearInterval(t);
  }, [isVisible, stepIdx]);

  const ex = HERO_EXAMPLES[exIdx];
  const isHateExample = ex.kind === "hate";
  const VerdictIcon = isHateExample ? AlertTriangle : ex.verdict === "Opinion" ? MessageSquare : (VERDICT_ICON[ex.verdict] || CheckCircle2);
  const verdictColor = isHateExample ? "#D88D71" : ex.verdict === "Opinion" ? C.opinion : (VERDICT_TEXT_COLOR[ex.verdict] || C.supported);

  return (
    <div ref={worldRef} className="fl-fact-world" role="region" aria-label="A live demonstration of fact checking and hate speech review">
      <div className="fl-world-topline">
        <span className={isHateExample ? "is-context" : ""}><i /> {isHateExample ? "HATE SPEECH REVIEW" : "LIVE CASE STUDY"}</span>
        <span>{String(exIdx + 1).padStart(2, "0")} <b>/</b> {String(HERO_EXAMPLES.length).padStart(2, "0")}</span>
      </div>
      <div className={`fl-world-stage ${isHateExample ? "is-hate-review" : ""}`}>
        <Suspense fallback={<div className="fl-world-webgl fl-world-webgl-loading" aria-hidden="true" />}>
          <FactLensWorld step={stepIdx} />
        </Suspense>
        <svg className="fl-world-routes" viewBox="0 0 900 660" preserveAspectRatio="none" aria-hidden="true">
          <path className={stepIdx >= 1 ? "is-lit" : ""} d="M130 220 C235 195 245 220 342 285" />
          <path className={stepIdx >= 2 ? "is-lit" : ""} d="M775 175 C650 185 638 225 560 285" />
          <path className={stepIdx >= 3 ? "is-lit" : ""} d="M760 470 C660 438 645 397 555 365" />
          <path className={stepIdx >= 4 ? "is-lit" : ""} d="M155 465 C260 440 270 397 350 365" />
          <circle cx="130" cy="220" r="4" /><circle cx="775" cy="175" r="4" />
          <circle cx="760" cy="470" r="4" /><circle cx="155" cy="465" r="4" />
        </svg>
        <div className="fl-world-claim" aria-live="polite">
          <span className="fl-world-lens-label">{isHateExample ? "HARMFUL LANGUAGE UNDER REVIEW" : "CLAIM UNDER REVIEW"}</span>
          <p dir={ex.dir} key={`${exIdx}-claim`}>{ex.claim}</p>
          <span className="fl-world-lens-state">{isHateExample ? (stepIdx >= 4 ? "CONTEXT REVIEW COMPLETE" : "CHECKING TARGET AND CUES") : stepIdx >= 4 ? "EVIDENCE ALIGNED" : RUN_STEPS[Math.min(stepIdx, RUN_STEPS.length - 1)].label.toUpperCase()}</span>
          <i className={stepIdx >= 4 ? "is-settled" : "is-reading"} />
        </div>
        <div className={`fl-world-node fl-world-node-language ${stepIdx >= 1 ? "is-active" : ""} ${isHateExample ? "is-context-node" : ""}`}>
          <span className="fl-world-node-symbol">{isHateExample ? <MessageSquare /> : <Languages />}</span><span><small>{isHateExample ? "01 · LANGUAGE CUES" : "01 · LANGUAGE"}</small><b>{isHateExample ? stepIdx >= 1 ? "Group directed wording" : "Reading language" : stepIdx >= 1 ? "English + Urdu" : "Reading claim"}</b></span>
        </div>
        <div className={`fl-world-node fl-world-node-source ${stepIdx >= 2 ? "is-active" : ""} ${isHateExample ? "is-context-node" : ""}`}>
          <span className="fl-world-node-symbol">{isHateExample ? <UsersRound /> : <Database />}</span><span><small>{isHateExample ? "02 · TARGET GROUP" : "02 · EVIDENCE"}</small><b>{stepIdx >= 2 ? (isHateExample ? "Refugees" : ex.source) : isHateExample ? "Who is affected?" : "Source retrieval"}</b></span>
        </div>
        <div className={`fl-world-node fl-world-node-context ${stepIdx >= 3 ? "is-active" : ""} ${isHateExample ? "is-context-node" : ""}`}>
          <span className="fl-world-node-symbol"><ShieldCheck /></span><span><small>03 · {isHateExample ? "HARM REVIEW" : "CONTEXT"}</small><b>{stepIdx >= 3 ? (isHateExample ? "Meaning and impact" : "Harm review") : isHateExample ? "Reading context" : "Language check"}</b></span>
        </div>
        <div className={`fl-world-verdict ${stepIdx >= 4 ? "is-visible" : ""} ${isHateExample ? "is-context-verdict" : ""}`} style={{ "--world-verdict": verdictColor }}>
          {stepIdx >= 4 ? <><VerdictIcon /><span>{ex.verdict}</span><small>{ex.confidence === "Unavailable" ? "context considered" : `${ex.confidence} confidence`}</small></> : <><span className="fl-world-verdict-pulse" /><span>Reading the record</span></>}
        </div>
      </div>
      <div className="fl-world-footline">
        <span>{stepIdx >= 3 ? ex.receipt : isHateExample ? "A language cue is reviewed with its target and context." : "One claim travels through language, evidence, and context."}</span>
        <div className="fl-world-scrubber" aria-label={`Example ${exIdx + 1} of ${HERO_EXAMPLES.length}`}>
          {HERO_EXAMPLES.map((example, index) => (
            <button key={example.claim} type="button" aria-label={`Show case ${index + 1}`} aria-pressed={index === exIdx} onClick={() => { setExIdx(index); setStepIdx(0); }} />
          ))}
        </div>
      </div>
    </div>
  );
}

function CinematicStage({ children }) {
  const stageRef = useRef(null);
  const trackPointer = useCallback((event) => {
    if (event.pointerType === "touch" || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    const stage = stageRef.current;
    const bounds = stage?.getBoundingClientRect();
    if (!stage || !bounds) return;
    const x = ((event.clientX - bounds.left) / bounds.width) * 2 - 1;
    const y = ((event.clientY - bounds.top) / bounds.height) * 2 - 1;
    const compact = window.innerWidth <= 640;
    stage.style.setProperty("--fl-scene-tilt-x", `${(-y * (compact ? 6 : 13)).toFixed(2)}deg`);
    stage.style.setProperty("--fl-scene-tilt-y", `${(x * (compact ? 8 : 19)).toFixed(2)}deg`);
    stage.style.setProperty("--fl-scene-light-x", `${50 + x * 36}%`);
    stage.style.setProperty("--fl-scene-light-y", `${42 + y * 34}%`);
  }, []);
  const resetPointer = useCallback(() => {
    const stage = stageRef.current;
    if (!stage) return;
    ["--fl-scene-tilt-x", "--fl-scene-tilt-y", "--fl-scene-light-x", "--fl-scene-light-y"].forEach((property) => stage.style.removeProperty(property));
  }, []);

  return (
    <div ref={stageRef} className="fl-cinematic-stage" onPointerMove={trackPointer} onPointerLeave={resetPointer}>
      <div className="fl-cinematic-halo" aria-hidden="true" />
      <div className="fl-cinematic-ring fl-cinematic-ring-wide" aria-hidden="true"><i /><span /></div>
      <div className="fl-cinematic-ring fl-cinematic-ring-tall" aria-hidden="true"><i /><span /></div>
      <div className="fl-cinematic-rig">
        <div className="fl-cinematic-card">{children}</div>
      </div>
      <div className="fl-cinematic-glint" aria-hidden="true" />
    </div>
  );
}

function SearchTrail({ steps }) {
  const STATE_COLOR = { done: C.supported, warn: C.warn, info: C.info };
  const STATE_ICON = { done: CheckCircle2, warn: AlertTriangle, info: Globe2 };
  return (
    <div className="mt-3 flex flex-col gap-1.5 pl-1">
      {steps.map((s, i) => {
        const Icon = STATE_ICON[s.state];
        return (
          <div key={i} className="flex items-center gap-2 fl-rise" style={{ animationDelay: `${i * 0.05}s` }}>
            <Icon className="w-3.5 h-3.5 shrink-0" style={{ color: STATE_COLOR[s.state] }} />
            <span className="text-xs" style={{ color: C.inkSoft, fontFamily: MONO }}>{s.label}</span>
          </div>
        );
      })}
    </div>
  );
}

function Toast({ message, onDone }) {
  useEffect(() => {
    const t = setTimeout(onDone, 1800);
    return () => clearTimeout(t);
  }, [onDone]);
  return (
    <div
      role="status"
      className="fixed left-1/2 bottom-8 z-50 flex items-center gap-2 px-4 py-2.5 rounded-xl"
      style={{ animation: "flToastIn 0.3s cubic-bezier(.2,.8,.3,1) both", backgroundColor: C.paperRaised, color: C.ink, border: `1px solid ${C.lineStrong}`, fontSize: "0.85rem", fontWeight: 600, boxShadow: C.shadowLg }}
    >
      <Check className="w-4 h-4" style={{ color: C.supported }} />
      {message}
    </div>
  );
}

function FactLensPreloader() {
  const [visible, setVisible] = useState(() => typeof window !== "undefined" && !window.matchMedia?.("(prefers-reduced-motion: reduce)").matches);
  const [leaving, setLeaving] = useState(false);
  const [progress, setProgress] = useState(0);

  useEffect(() => {
    if (!visible) return undefined;
    const startedAt = window.performance.now();
    const progressTimer = window.setInterval(() => {
      const elapsed = window.performance.now() - startedAt;
      setProgress(Math.min(100, Math.floor((elapsed / 1650) * 100)));
    }, 24);
    const exitTimer = window.setTimeout(() => setLeaving(true), 1120);
    const closeTimer = window.setTimeout(() => setVisible(false), 1890);
    return () => {
      window.clearInterval(progressTimer);
      window.clearTimeout(exitTimer);
      window.clearTimeout(closeTimer);
    };
  }, [visible]);

  if (!visible) return null;
  const bootLetters = "FactLens".split("");
  return (
    <div className={`fl-preloader${leaving ? " is-leaving" : ""}`} role="status" aria-live="polite" aria-label={`FactLens is loading, ${progress}%`}>
      <div className="fl-boot-blueprint" aria-hidden="true"><i /><i /><i /></div>
      <span className="fl-boot-corner is-tl">FACTLENS / EVIDENCE ENGINE</span>
      <span className="fl-boot-corner is-tr">EN · اردو</span>
      <span className="fl-boot-corner is-bl">TWO LENSES</span>
      <span className="fl-boot-corner is-br">FACT CHECK · HATE REVIEW</span>
      <div className="fl-boot-inner">
        <div className="fl-boot-stack" aria-hidden="true">
          <span className="fl-boot-stack-layer is-base" />
          <span className="fl-boot-stack-layer is-middle" />
          <span className="fl-boot-stack-layer is-top" />
          <span className="fl-boot-stack-glint" />
          <span className="fl-boot-stack-mark"><Search strokeWidth={2.1} /></span>
        </div>
        <p className="fl-boot-wordmark" aria-hidden="true">
          {bootLetters.map((letter, index) => <span key={`${letter}-${index}`} className={index > 3 ? "is-brand" : ""} style={{ "--fl-li": index }}>{letter}</span>)}
        </p>
        <p className="fl-boot-status" aria-hidden="true">
          <span>opening the evidence lens</span>
          <span>bringing claims into focus</span>
          <span>preparing both review paths</span>
          <span>making room for the receipts</span>
        </p>
        <div className="fl-boot-meter" role="progressbar" aria-label="Loading FactLens" aria-valuemin={0} aria-valuemax={100} aria-valuenow={progress} style={{ "--fl-boot-pct": progress }}><i /><b>{progress}%</b></div>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// SCREEN 1 - INPUT
// ---------------------------------------------------------------------------

const EXAMPLE_ICON = { eiffel: Landmark, coref: Link2, urdu: Languages, opinion: MessageSquare, science: FlaskConical, vaccine: Syringe };
const CATEGORY_COLOR = { factcheck: C.brand, hatespeech: C.warn };

// Interactive cursor-colored pixel grid (inspired by Render's compute matrix):
// draws subtle grid lines and lights up hovered + neighboring cells with dithered neon pixel blocks that trail and fade.
function CursorPixelGrid({ palette = "green", clipSelector = null } = {}) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const CELL = 64;
    const SUB = 8; // 8x8 dithered pixel blocks inside each active cell
    const GREEN_PALETTE = [
      [132, 169, 140], // sage green
      [88, 129, 87],   // army green
      [163, 177, 138], // olive sage
      [82, 183, 136],  // forest mint
      [183, 206, 178], // pale sage
    ];
    const BROWN_PALETTE = [
      [143, 98, 68],   // toasted walnut
      [171, 125, 91],  // warm chestnut
      [190, 157, 123], // soft caramel
      [119, 79, 55],   // deep cocoa
      [216, 195, 169], // pale oat
    ];
    const activeCells = new Map();
    const pointer = { x: -999, y: -999, active: false };
    let raf = 0;

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.floor(window.innerWidth * dpr);
      canvas.height = Math.floor(window.innerHeight * dpr);
      canvas.style.width = `${window.innerWidth}px`;
      canvas.style.height = `${window.innerHeight}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    resize();

    const activateCell = (gx, gy, intensity) => {
      const key = `${gx},${gy}`;
      const existing = activeCells.get(key);
      if (existing) {
        existing.life = Math.max(existing.life, intensity);
        return;
      }
      const darkTheme = document.documentElement.dataset.theme === "dark";
      const PALETTE = palette === "warm" && !darkTheme ? BROWN_PALETTE : GREEN_PALETTE;
      const color = PALETTE[(Math.abs(gx * 7 + gy * 13) + Math.floor(Math.random() * 2)) % PALETTE.length];
      // deterministic-looking pixel dither mask per cell
      const mask = [];
      for (let r = 0; r < SUB; r++) {
        for (let c = 0; c < SUB; c++) {
          if (Math.random() > 0.38) mask.push([c, r, Math.random() > 0.78 ? 1 : 0]);
        }
      }
      activeCells.set(key, { gx, gy, life: intensity, color, mask });
    };

    const onMove = (e) => {
      pointer.x = e.clientX;
      pointer.y = e.clientY;
      pointer.active = true;
      const gx = Math.floor(e.clientX / CELL);
      const gy = Math.floor(e.clientY / CELL);
      activateCell(gx, gy, 1.0);
      // light up a cluster of neighboring cells so the trail feels organic
      const offsets = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, -1]];
      for (const [dx, dy] of offsets) {
        if (Math.random() > 0.42) activateCell(gx + dx, gy + dy, 0.55 + Math.random() * 0.35);
      }
    };

    const onLeave = () => { pointer.active = false; };
    const coarsePointer = window.matchMedia?.("(pointer: coarse)").matches;

    const draw = () => {
      const w = window.innerWidth;
      const h = window.innerHeight;
      ctx.clearRect(0, 0, w, h);
      const clipElement = clipSelector ? document.querySelector(clipSelector) : null;
      const clipBottom = clipElement ? Math.max(0, Math.min(h, clipElement.getBoundingClientRect().top)) : h;
      ctx.save();
      ctx.beginPath();
      ctx.rect(0, 0, w, clipBottom);
      ctx.clip();

      const darkTheme = document.documentElement.dataset.theme === "dark";
      const warmLight = palette === "warm" && !darkTheme;

      // subtle cursor radial glow
      if (pointer.active) {
        const grad = ctx.createRadialGradient(pointer.x, pointer.y, 0, pointer.x, pointer.y, 240);
        grad.addColorStop(0, warmLight ? "rgba(171, 125, 91, 0.16)" : "rgba(132, 169, 140, 0.14)");
        grad.addColorStop(0.5, warmLight ? "rgba(119, 79, 55, 0.07)" : "rgba(88, 129, 87, 0.06)");
        grad.addColorStop(1, "transparent");
        ctx.fillStyle = grad;
        ctx.fillRect(0, 0, w, h);
      }

      // Keep the pixel grid visible against both paper and charcoal surfaces.
      ctx.strokeStyle = darkTheme
        ? "rgba(160, 201, 168, 0.12)"
        : warmLight ? "rgba(107, 73, 51, 0.19)" : "rgba(31, 72, 44, 0.17)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let x = 0; x <= w; x += CELL) {
        ctx.moveTo(x + 0.5, 0);
        ctx.lineTo(x + 0.5, h);
      }
      for (let y = 0; y <= h; y += CELL) {
        ctx.moveTo(0, y + 0.5);
        ctx.lineTo(w, y + 0.5);
      }
      ctx.stroke();

      // active cursor-colored cells with pixel-art sub-blocks
      const subSize = CELL / SUB;
      for (const [key, cell] of activeCells.entries()) {
        cell.life -= 0.022;
        if (cell.life <= 0) {
          activeCells.delete(key);
          continue;
        }
        const x0 = cell.gx * CELL;
        const y0 = cell.gy * CELL;
        const [r, g, b] = cell.color;
        const alpha = cell.life * 0.42;

        ctx.fillStyle = `rgba(${r}, ${g}, ${b}, ${alpha * 0.45})`;
        ctx.fillRect(x0 + 1, y0 + 1, CELL - 2, CELL - 2);

        for (const [cx, cy, bright] of cell.mask) {
          ctx.fillStyle = bright
            ? `rgba(${warmLight ? "255, 246, 232" : "245, 247, 245"}, ${cell.life * 0.65})`
            : `rgba(${r}, ${g}, ${b}, ${cell.life * 0.8})`;
          ctx.fillRect(x0 + cx * subSize + 1, y0 + cy * subSize + 1, subSize - 1.5, subSize - 1.5);
        }

        ctx.strokeStyle = `rgba(${r}, ${g}, ${b}, ${cell.life * 0.65})`;
        ctx.strokeRect(x0 + 0.5, y0 + 0.5, CELL - 1, CELL - 1);
      }
      ctx.restore();

      raf = requestAnimationFrame(draw);
    };

    const onResize = () => {
      resize();
      if (coarsePointer) draw();
    };
    window.addEventListener("resize", onResize);
    window.addEventListener("mousemove", onMove, { passive: true });
    window.addEventListener("mouseleave", onLeave);
    if (coarsePointer) draw();
    else raf = requestAnimationFrame(draw);

    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", onResize);
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseleave", onLeave);
    };
  }, [palette, clipSelector]);

  return <canvas ref={canvasRef} className="fixed inset-0 pointer-events-none z-0" aria-hidden="true" />;
}

const MEGA_MENUS = {
  pipelines: {
    columns: [
      {
        heading: "VERIFICATION ENGINES",
        items: [
          { title: "Fact Verification", desc: "Seven stage claim extraction, BM25 + BGE retrieval and DeBERTa NLI.", action: "pipeline:fact" },
          { title: "Hate Speech Module", desc: "Hate / Offensive / Normal classification with target & cues.", action: "pipeline:hate" },
          { title: "Bilingual Urdu Engine", desc: "Auto detects Urdu script, translates and maps regional evidence.", action: "sample:urdu" },
        ],
      },
      {
        heading: "INPUT MODES",
        items: [
          { title: "Text & Claims", desc: "Paste articles, posts or claims with several sentences, up to 3,000 characters.", action: "scroll:analyzer" },
          { title: "Faster Whisper Mic", desc: "Live English & Urdu voice dictation directly in the browser.", action: "scroll:analyzer" },
          { title: "Audio Clip Upload", desc: "Upload .mp3, .wav or .m4a recordings for automatic transcription.", action: "scroll:analyzer" },
        ],
      },
    ],
    feature: {
      badge: "DUAL LENS PIPELINE",
      title: "Fact Checking + Contextual Harm in one Case File",
      desc: "Inspect atomic sub claims, coreference links, BM25 scores and Wikipedia fallbacks in real time.",
      action: "scroll:pipeline",
      cta: "Explore the curve",
    },
  },
  datasets: {
    columns: [
      {
        heading: "FACT BENCHMARKS",
        items: [
          { title: "FEVER & FEVEROUS", desc: "Encyclopedic claim verification with Wikipedia sources.", action: "sample:eiffel" },
          { title: "SciFact", desc: "Biomedical & physical science claim verification corpus.", action: "sample:science" },
          { title: "AVeriTeC 2024", desc: "Real world, multi step and time based fact checking.", action: "sample:coref" },
        ],
      },
      {
        heading: "URDU & HATE SPEECH",
        items: [
          { title: "UrduFactCheck & ULNC", desc: "Regional Urdu news & fact verification corpus.", action: "sample:urdu" },
          { title: "HateXplain (19.1k)", desc: "Target group and rationale annotated hate speech dataset.", action: "pipeline:hate" },
          { title: "HateCheck Suite", desc: "Diagnostic tests for negation, slurs & neutral mentions.", action: "pipeline:hate" },
        ],
      },
    ],
    feature: {
      badge: "UNIFIED CORPUS",
      title: "Hybrid Sparse + Dense Search",
      desc: "BM25Plus lexical matching paired with BAAI bge base en 1.5 embeddings and bounded retry.",
      action: "scroll:samples",
      cta: "Try a sample",
    },
  },
  architecture: {
    columns: [
      {
        heading: "NLP STACK",
        items: [
          { title: "LingMessCoref", desc: "Resolves pronouns across sentences automatically.", action: "sample:coref" },
          { title: "spaCy Dependency Rules", desc: "Separates checkable facts from subjective opinions & fragments.", action: "sample:opinion" },
          { title: "DeBERTa v3 NLI", desc: "Cross encoder scoring Supported, Refuted and Not Enough Evidence.", action: "scroll:pipeline" },
        ],
      },
      {
        heading: "STREAMING & FALLBACKS",
        items: [
          { title: "Live NDJSON Trace", desc: "Streams every retrieval step & verdict live as it runs.", action: "scroll:analyzer" },
          { title: "Wikipedia Fallback", desc: "Optional live lookup when local benchmark corpora are inconclusive.", action: "scroll:pipeline" },
        ],
      },
    ],
    feature: {
      badge: "LIVE ARCHITECTURE",
      title: "Zero Black Box Verdicts",
      desc: "Every verdict exposes its retrieval trail, confidence score and source passage.",
      action: "scroll:pipeline",
      cta: "View pipeline flow",
    },
  },
};

function MegaMenuNav({ onAction, onOpenCases, caseCount }) {
  const [openMenu, setOpenMenu] = useState(null);
  const closeTimer = useRef(null);

  const open = (key) => {
    clearTimeout(closeTimer.current);
    setOpenMenu(key);
  };
  const scheduleClose = () => {
    clearTimeout(closeTimer.current);
    closeTimer.current = setTimeout(() => setOpenMenu(null), 160);
  };

  const activeData = openMenu ? MEGA_MENUS[openMenu] : null;

  return (
    <header className="fl-topbar w-full" onMouseLeave={scheduleClose}>
      <div className="flex h-16 w-full items-center justify-between gap-4 px-5 sm:px-8 xl:px-12 2xl:px-16">
        <div className="flex items-center gap-6">
          <Logo />
          <nav className="fl-mega-links hidden md:flex items-center gap-1" aria-label="Primary navigation">
            {[
              ["pipelines", "Pipelines"],
              ["datasets", "Datasets"],
              ["architecture", "Architecture"],
            ].map(([key, label]) => {
              const isOpen = openMenu === key;
              return (
                <button
                  key={key}
                  type="button"
                  onMouseEnter={() => open(key)}
                  onFocus={() => open(key)}
                  onClick={() => setOpenMenu(isOpen ? null : key)}
                  aria-expanded={isOpen}
                  aria-controls="fl-mega-panel"
                  className="fl-mega-trigger inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors"
                  style={{
                    color: isOpen ? C.ink : C.inkSoft,
                    backgroundColor: isOpen ? C.paperSoft : "transparent",
                    fontFamily: BODY,
                  }}
                >
                  {label}
                  <ChevronDown className="w-3.5 h-3.5 transition-transform duration-200" style={{ transform: isOpen ? "rotate(180deg)" : "rotate(0deg)" }} />
                </button>
              );
            })}
            <button
              type="button"
              onMouseEnter={() => setOpenMenu(null)}
              onClick={() => onAction("scroll:pipeline")}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors hover:bg-white/5"
              style={{ color: C.inkSoft, fontFamily: BODY }}
            >
              How it works
            </button>
          </nav>
        </div>

        <div className="flex items-center gap-2.5">
          <button type="button" onClick={onOpenCases} className="fl-casefiles-nav" title="Open saved case files">
            <FolderOpen className="w-4 h-4" /><span>Case files</span><b>{caseCount}</b>
          </button>
          <button
            type="button"
            onClick={() => onAction("scroll:faq")}
            className="fl-mega-faq hidden sm:inline-flex px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors hover:bg-white/5"
            style={{ color: C.inkSoft, fontFamily: BODY }}
          >
            FAQ
          </button>
          <PresentationToggle />
          <ThemeToggle />
          <div className="fl-engine-status hidden lg:flex items-center gap-2 px-3 py-1.5 rounded-full text-xs font-semibold" style={{ backgroundColor: C.paperRaised, border: `1px solid ${C.lineStrong}` }}>
            <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
            <span style={{ fontFamily: MONO, color: C.inkSoft }}>NLP Engine • Active</span>
          </div>
        </div>
      </div>

      {activeData && (
        <div
          id="fl-mega-panel"
          role="region"
          aria-label={`${openMenu} menu`}
          onMouseEnter={() => clearTimeout(closeTimer.current)}
          className="fl-menu-drop absolute left-0 right-0 top-16 z-50"
          style={{
            backgroundColor: C.paperRaised,
            backdropFilter: "blur(20px)",
            borderColor: C.lineStrong,
            boxShadow: C.shadowLg,
          }}
        >
          <div className="fl-mega-panel w-full px-5 sm:px-8 xl:px-12 2xl:px-16 py-7">
            <div className="fl-mega-heading"><span>FACTLENS / EXPLORE</span><b>{openMenu}</b><i /></div>
            <div className="fl-mega-grid grid md:grid-cols-[1fr_1fr_290px] gap-8">
            {activeData.columns.map((col) => (
              <div className="fl-mega-column" key={col.heading}>
                <p className="fl-mega-column-title text-[10px] font-bold uppercase tracking-widest mb-3" style={{ color: C.inkFaint, fontFamily: MONO }}>{col.heading}</p>
                <div className="flex flex-col gap-1.5">
                  {col.items.map((item, itemIndex) => (
                    <button
                      key={item.title}
                      type="button"
                      onClick={() => { setOpenMenu(null); onAction(item.action); }}
                      className="fl-mega-item text-left p-2.5 rounded-xl transition-all group"
                    >
                      <div className="flex items-center gap-2.5">
                        <span className="fl-mega-item-index">{String(itemIndex + 1).padStart(2, "0")}</span>
                        <span className="fl-mega-item-title flex-1 text-sm font-semibold transition-colors" style={{ color: C.ink, fontFamily: BODY }}>{item.title}</span>
                        <ArrowRight className="fl-mega-item-arrow w-3.5 h-3.5" style={{ color: C.brand }} />
                      </div>
                      <p className="fl-mega-item-desc text-xs mt-0.5 leading-snug" style={{ color: C.inkFaint, fontFamily: BODY }}>{item.desc}</p>
                    </button>
                  ))}
                </div>
              </div>
            ))}

            <div
              className="fl-mega-feature p-5 rounded-2xl flex flex-col justify-between relative overflow-hidden"
              style={{
                background: "linear-gradient(145deg, color-mix(in srgb, var(--fl-brand-soft) 78%, var(--fl-paper-raised)), color-mix(in srgb, var(--fl-brand-soft) 36%, var(--fl-paper-raised)))",
                border: `1px solid ${C.lineStrong}`,
              }}
            >
              <div>
                <span className="inline-block px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider mb-2.5" style={{ backgroundColor: C.brandSoft, color: C.brandInk, fontFamily: MONO }}>
                  {activeData.feature.badge}
                </span>
                <span className="fl-mega-feature-mark"><Network aria-hidden="true" /></span>
                <p className="text-sm font-bold leading-snug" style={{ color: C.ink, fontFamily: DISPLAY }}>{activeData.feature.title}</p>
                <p className="text-xs mt-2 leading-relaxed" style={{ color: C.inkSoft, fontFamily: BODY }}>{activeData.feature.desc}</p>
              </div>
              <button
                type="button"
                onClick={() => { setOpenMenu(null); onAction(activeData.feature.action); }}
                className="mt-4 inline-flex items-center gap-1.5 text-xs font-bold hover:gap-2.5 transition-all"
                style={{ color: C.brandInk, fontFamily: BODY }}
              >
                {activeData.feature.cta}
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}

function FactLensStorySection({ onFactStory, onHateStory }) {
  const factChapterRef = useRef(null);
  const hateChapterRef = useRef(null);
  const factSceneRef = useRef(null);
  const hateSceneRef = useRef(null);
  const walkerRef = useRef(null);
  const factTransferRef = useRef(null);
  const hateTransferRef = useRef(null);
  const lastScrollY = useRef(0);
  const scrollDirectionRef = useRef("down");
  const [walkStep, setWalkStep] = useState("message");
  const [storySampleIndex, setStorySampleIndex] = useState(0);
  const [typedLength, setTypedLength] = useState(0);
  const walkStepRef = useRef("message");
  const currentStorySample = STORY_WALKTHROUGHS[storySampleIndex];
  const currentStorySampleRef = useRef(currentStorySample);
  const scheduleWalkerUpdate = useRef(null);
  useEffect(() => {
    currentStorySampleRef.current = currentStorySample;
  }, [currentStorySample]);
  const visibleClaim = walkStep === "typing" ? currentStorySample.text.slice(0, typedLength)
    : ["checking", "result"].includes(walkStep) ? currentStorySample.text : "";
  const currentHateSample = HATE_STORY_EXAMPLES[storySampleIndex % HATE_STORY_EXAMPLES.length];
  const hateSampleText = currentHateSample.text;
  const visibleHateText = walkStep === "typing" ? hateSampleText.slice(0, typedLength)
    : ["checking", "result"].includes(walkStep) ? hateSampleText : "";
  const StoryVerdictIcon = currentStorySample.verdict === "Supported" ? CheckCircle2
    : currentStorySample.verdict === "Refuted" ? XCircle
      : currentStorySample.verdict === "Mixed" ? AlertTriangle : currentStorySample.verdict === "Non-Checkable" ? MinusCircle : HelpCircle;

  useEffect(() => {
    let frame = 0;
    let idleTimer;
    lastScrollY.current = window.scrollY;
    const updateRunner = () => {
      frame = 0;
      const factRect = factChapterRef.current?.getBoundingClientRect();
      const hateRect = hateChapterRef.current?.getBoundingClientRect();
      if (!factRect || !hateRect) return;

      const viewportHeight = window.innerHeight;
      const reduceMotion = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      const isVisible = factRect.top < viewportHeight && hateRect.bottom > 0;
      const scrollDelta = window.scrollY - lastScrollY.current;
      lastScrollY.current = window.scrollY;
      if (scrollDelta !== 0) scrollDirectionRef.current = scrollDelta < 0 ? "up" : "down";
      const factScene = factSceneRef.current;
      const hateScene = hateSceneRef.current;
      const walker = walkerRef.current;
      const factTransfer = factTransferRef.current;
      const hateTransfer = hateTransferRef.current;
      const direction = scrollDirectionRef.current;
      const factSceneRect = factScene?.getBoundingClientRect();
      const hateSceneRect = hateScene?.getBoundingClientRect();
      const factCenter = factSceneRect ? factSceneRect.top + window.scrollY + factSceneRect.height * .5 : 0;
      const hateCenter = hateSceneRect ? hateSceneRect.top + window.scrollY + hateSceneRect.height * .5 : factCenter + 1;
      const focusPosition = window.scrollY + viewportHeight * .56;
      const storyJourney = Math.max(0, Math.min(1, (focusPosition - factCenter) / Math.max(1, hateCenter - factCenter)));
      const interSceneProgress = Math.max(0, Math.min(1, (storyJourney - .3) / .4));
      const isCrossingScenes = storyJourney > .3 && storyJourney < .7;
      if (factScene) {
        factScene.dataset.stage = walkStepRef.current === "checking" ? "checking" : walkStepRef.current === "result" ? "result" : "typing";
        factScene.dataset.walkStep = walkStepRef.current;
        factScene.dataset.mood = walkStepRef.current === "result" ? currentStorySampleRef.current.verdict : "neutral";
      }
      if (hateScene) {
        hateScene.dataset.stage = walkStepRef.current === "checking" ? "checking" : walkStepRef.current === "result" ? "result" : "waiting";
        hateScene.dataset.walkStep = walkStepRef.current;
        hateScene.dataset.mood = walkStepRef.current === "result" ? "Hate" : "neutral";
      }
      if (walker) {
        const activeScene = storyJourney < .5 ? factScene : hateScene;
        const sceneRect = activeScene?.getBoundingClientRect();
        const routeProgress = { message: .08, take: .08, paste: .92, typing: .92, checking: .92, result: .92, return: .08 }[walkStepRef.current] ?? .08;
        const figureHeight = walker.getBoundingClientRect().height || 200;
        const getRoutePoint = (scene, progress) => {
          try {
            const routeSvg = scene?.querySelector(".fl-scene-route");
            const path = routeSvg?.querySelector(window.innerWidth <= 560 ? ".fl-route-mobile" : ".fl-route-desktop");
            if (!routeSvg || !path) return undefined;
            const localPoint = path.getPointAtLength(path.getTotalLength() * progress);
            const routeRect = routeSvg.getBoundingClientRect();
            const viewBox = routeSvg.viewBox.baseVal;
            return { x: routeRect.left + (localPoint.x / viewBox.width) * routeRect.width, y: routeRect.top + (localPoint.y / viewBox.height) * routeRect.height };
          } catch {
            return undefined;
          }
        };
        let routePoint = getRoutePoint(activeScene, routeProgress);
        if (isCrossingScenes) {
          const departure = getRoutePoint(factScene, .92);
          const arrival = getRoutePoint(hateScene, .08);
          if (departure && arrival) {
            const t = interSceneProgress * interSceneProgress * (3 - 2 * interSceneProgress);
            routePoint = {
              x: departure.x + (arrival.x - departure.x) * t,
              y: departure.y + (arrival.y - departure.y) * t + Math.sin(t * Math.PI) * Math.min(86, viewportHeight * .12),
            };
          }
        }
        const targetLeft = routePoint ? routePoint.x - walker.offsetWidth / 2 : sceneRect ? sceneRect.left + sceneRect.width * .4 - walker.offsetWidth / 2 : 0;
        const targetTop = routePoint ? routePoint.y : sceneRect ? sceneRect.top + sceneRect.height * .62 : 0;
        const left = isCrossingScenes
          ? Math.max(8, Math.min(window.innerWidth - walker.offsetWidth - 8, targetLeft))
          : sceneRect ? Math.max(sceneRect.left + 8, Math.min(sceneRect.right - walker.offsetWidth - 8, targetLeft)) : 0;
        const top = isCrossingScenes
          ? Math.max(82, Math.min(viewportHeight - figureHeight * .48, targetTop))
          : sceneRect ? Math.max(sceneRect.top + figureHeight * .48, Math.min(sceneRect.bottom - figureHeight * .48, targetTop)) : 0;
        const scriptedTravel = ["paste", "return"].includes(walkStepRef.current);
        const scrollTravel = isCrossingScenes && Math.abs(scrollDelta) > 0.5;
        const moving = scriptedTravel || scrollTravel;
        walker.style.left = `${left}px`;
        walker.style.top = `${top}px`;
        walker.style.opacity = isVisible ? "1" : "0";
        const facing = isCrossingScenes ? direction === "down" ? "left" : "right" : walkStepRef.current === "take" ? "left" : ["paste", "typing", "checking", "result"].includes(walkStepRef.current) ? "right" : "left";
        walker.style.transform = `translate3d(0, -50%, 0) scaleX(${facing === "left" ? -1 : 1})`;
        walker.dataset.direction = facing === "left" ? "down" : "up";
        walker.dataset.walkStep = walkStepRef.current;
        walker.dataset.mood = !isCrossingScenes && activeScene === hateScene && walkStepRef.current === "result" ? "Hate" : !isCrossingScenes && walkStepRef.current === "result" ? currentStorySampleRef.current.verdict : "neutral";
        walker.classList.toggle("is-walking", !reduceMotion && isVisible && moving);
        walker.classList.toggle("is-scroll-walking", !reduceMotion && isVisible && scrollTravel);
        walker.classList.toggle("is-taking", !isCrossingScenes && walkStepRef.current === "take");
        walker.classList.toggle("is-carrying", !isCrossingScenes && walkStepRef.current === "paste");
        walker.classList.toggle("is-pasting", !isCrossingScenes && walkStepRef.current === "typing");
        walker.classList.toggle("is-jumping", !isCrossingScenes && walkStepRef.current === "result" && walker.dataset.mood === "Supported");
        walker.classList.toggle("is-hiding-face", !isCrossingScenes && walkStepRef.current === "result" && walker.dataset.mood === "Refuted");
        walker.classList.toggle("is-reacting", !isCrossingScenes && walkStepRef.current === "result");
      }
      if (factTransfer) {
        const transfer = { take: 0, paste: .72, typing: 1 }[walkStepRef.current] ?? 0;
        factTransfer.style.left = `${7 + transfer * 39}%`;
        factTransfer.style.top = `${39 + transfer * 3}%`;
        factTransfer.style.opacity = ["take", "paste", "typing"].includes(walkStepRef.current) ? "1" : "0";
      }
      if (hateTransfer) {
        const transfer = { take: 0, paste: .72, typing: 1 }[walkStepRef.current] ?? 0;
        hateTransfer.style.left = `${7 + transfer * 39}%`;
        hateTransfer.style.top = `${42 + transfer * 2}%`;
        hateTransfer.style.opacity = ["take", "paste", "typing"].includes(walkStepRef.current) ? "1" : "0";
      }
    };
    const schedule = () => {
      if (frame) return;
      frame = window.requestAnimationFrame(updateRunner);
    };
    scheduleWalkerUpdate.current = schedule;
    const handleScroll = () => {
      schedule();
      window.clearTimeout(idleTimer);
      idleTimer = window.setTimeout(() => {
        if (!["paste", "return"].includes(walkStepRef.current)) walkerRef.current?.classList.remove("is-walking", "is-scroll-walking");
      }, 180);
    };
    updateRunner();
    window.addEventListener("scroll", handleScroll, { passive: true });
    window.addEventListener("resize", schedule);
    return () => {
      window.removeEventListener("scroll", handleScroll);
      window.removeEventListener("resize", schedule);
      window.clearTimeout(idleTimer);
      scheduleWalkerUpdate.current = null;
      if (frame) window.cancelAnimationFrame(frame);
    };
  }, []);

  useEffect(() => { scheduleWalkerUpdate.current?.(); }, [walkStep, storySampleIndex]);

  useEffect(() => {
    let timeoutId;
    let typingInterval;
    let active = false;
    let stepIndex = 0;
    const sequence = [
      ["message", 1600], ["take", 850], ["paste", 1150], ["typing", 1650], ["checking", 1650], ["result", 2300], ["return", 1050],
    ];
    const stop = () => {
      window.clearTimeout(timeoutId);
      window.clearInterval(typingInterval);
      timeoutId = undefined;
      typingInterval = undefined;
    };
    const play = () => {
      if (!active) return;
      const [nextStep, duration] = sequence[stepIndex];
      walkStepRef.current = nextStep;
      setWalkStep(nextStep);
      if (nextStep === "typing") {
        setTypedLength(0);
        const length = currentStorySampleRef.current.text.length;
        let count = 0;
        typingInterval = window.setInterval(() => {
          count = Math.min(length, count + Math.max(1, Math.ceil(length / 34)));
          setTypedLength(count);
          if (count >= length) window.clearInterval(typingInterval);
        }, 48);
      }
      timeoutId = window.setTimeout(() => {
        stepIndex += 1;
        if (stepIndex >= sequence.length) {
          stepIndex = 0;
          setStorySampleIndex((current) => (current + 1) % STORY_WALKTHROUGHS.length);
          setTypedLength(0);
        }
        play();
      }, duration);
    };
    const visibleScenes = new Set();
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => entry.isIntersecting ? visibleScenes.add(entry.target) : visibleScenes.delete(entry.target));
      const shouldPlay = visibleScenes.size > 0;
      if (shouldPlay && !active) { active = true; play(); }
      if (!shouldPlay && active) { active = false; stop(); }
    }, { threshold: .14 });
    if (factSceneRef.current) observer.observe(factSceneRef.current);
    if (hateSceneRef.current) observer.observe(hateSceneRef.current);
    return () => { active = false; stop(); observer.disconnect(); };
  }, []);

  const stages = [
    ["01", "A claim appears", "A bold headline or forwarded message lands in the feed."],
    ["02", "A pause before sharing", "Something feels uncertain, so the reader checks first."],
    ["03", "Evidence is compared", "FactLens retrieves relevant passages and weighs the claim."],
    ["04", "A clearer picture", "The result includes an explanation and sources, or says evidence is not enough."],
  ];
  const harmStages = [
    ["01", "A comment crosses a line", "A broad accusation about a community appears online."],
    ["02", "Intent and impact feel unclear", "The reader wants to understand the wording and context."],
    ["03", "Language is reviewed", "FactLens checks for potentially harmful cues and target language."],
    ["04", "Context comes into view", "A classification and explanation can inform a careful response."],
  ];
  const gatherVectors = [[0, -58], [0, 58], [-70, 0], [70, 0], [-52, -48], [52, -48], [52, 48], [-52, 48]];
  const gatherChars = (value, offset = 0, delayOffset = 0) => Array.from(value).map((character, index) => {
    const [x, y] = gatherVectors[(index + offset) % gatherVectors.length];
    const revealRank = ((index + delayOffset) * 13 + 7) % 34;
    return <span key={`${value}-${index}`} className="fl-gather-char" style={{ "--fl-gather-x": `${x}px`, "--fl-gather-y": `${y}px`, "--fl-gather-delay": `${Math.floor(revealRank / 3) * 180}ms`, "--fl-gather-tilt": `${(index % 2 ? 1 : -1) * (8 + index % 4 * 3)}deg` }}>{character === " " ? "\u00a0" : character}</span>;
  });

  return (
    <>
    <section className="fl-story" aria-label="Fact checking and harmful language stories">
      <article ref={factChapterRef} className="fl-story-chapter fl-story-fact" data-fl-reveal>
        <div className="fl-story-copy">
          <div className="fl-story-chapter-label"><span>01</span><i /> THE MOMENT OF DOUBT</div>
          <h3>Don't Just Believe It.<br /><em>Verify It.</em></h3>
          <p>A surprising post can move faster than its evidence. FactLens helps turn that pause into a source led check, so the reader can inspect what supports a claim and what remains uncertain.</p>
          <ol className="fl-story-steps">
            {stages.map(([n, title, detail]) => <li key={n}><span>{n}</span><div><b>{title}</b><small>{detail}</small></div></li>)}
          </ol>
          <button type="button" className="fl-story-action" onClick={onFactStory}>Check a claim <ArrowUpRight aria-hidden="true" /></button>
        </div>

        <div ref={factSceneRef} className="fl-story-scene fl-story-scene-fact" aria-label="Illustration of a reader carrying a post to a laptop, entering it, and reviewing the evidence">
          <svg className="fl-scene-route" viewBox="0 0 1000 800" preserveAspectRatio="none" aria-hidden="true"><path className="fl-route-desktop" d="M180 500 C245 405 295 410 330 475 S375 535 340 490" /><path className="fl-route-mobile" d="M90 480 C125 525 145 570 150 610 S175 650 165 620" /></svg>
          <div className="fl-scene-topline"><span>ILLUSTRATIVE FEED</span><span>CLAIM REVIEW / 01</span></div>
          <div className="fl-feed-post"><div className="fl-feed-account"><span className="fl-feed-avatar">N</span><span><b>Forwarded message</b><small>Looping sample · not a live post</small></span><span className="fl-feed-dots">•••</span></div><div className="fl-feed-headline">“{currentStorySample.text}”</div><div className="fl-feed-meta"><span>{walkStep === "message" ? "NEW MESSAGE" : "CLAIM PICKED UP"}</span><span>{currentStorySample.label}</span></div></div>
          <div className="fl-story-laptop fl-fact-laptop" aria-label="FactLens laptop review illustration">
            <div className="fl-laptop-lid"><div className="fl-laptop-camera" /><div className="fl-laptop-screen">
              <div className="fl-laptop-bar"><span className="fl-mini-brand"><Search /> FactLens</span><span>CLAIM REVIEW</span></div>
              <label className="fl-laptop-input"><small>PASTE CLAIM TO CHECK</small><textarea rows={3} value={visibleClaim} placeholder="Text will appear here as it is pasted…" readOnly aria-label="Illustrative claim input on laptop" /></label>
              <div className="fl-laptop-run"><span>Run fact check</span><ArrowRight /></div>
              <div className="fl-laptop-progress"><i /><i /><i /><i /></div>
              <div className="fl-laptop-verdict"><span className="fl-verdict-icon"><StoryVerdictIcon /></span><span><small>SAMPLE WALKTHROUGH · RESULT</small><b>{currentStorySample.label}</b><em>{currentStorySample.detail}</em></span></div>
              <div className="fl-laptop-source"><Database /><span>{currentStorySample.source}</span></div>
            </div></div><div className="fl-laptop-hinge" /><div className="fl-laptop-base"><span className="fl-laptop-keys" /><span className="fl-laptop-trackpad" /></div>
          </div>
          <div ref={factTransferRef} className="fl-text-transfer" aria-hidden="true"><span>“{currentStorySample.text.slice(0, 48)}{currentStorySample.text.length > 48 ? "…" : ""}”</span><i /></div>
          <span className="fl-scene-coordinate">STORYBOARD EXAMPLE · NOT A LIVE CHECK</span>
        </div>
      </article>

      <article ref={hateChapterRef} className="fl-story-chapter fl-story-harm" data-fl-reveal>
        <div className="fl-story-copy">
          <div className="fl-story-chapter-label"><span>02</span><i /> THE MOMENT OF IMPACT</div>
          <h3>Recognize Hate.<br /><em>Understand Its Impact.</em></h3>
          <p>Harmful language is not always obvious from a keyword alone. FactLens offers a first pass on potentially hateful wording and explains the cues it detects, while keeping context and human judgement in view.</p>
          <ol className="fl-story-steps">
            {harmStages.map(([n, title, detail]) => <li key={n}><span>{n}</span><div><b>{title}</b><small>{detail}</small></div></li>)}
          </ol>
          <button type="button" className="fl-story-action fl-story-action-harm" onClick={onHateStory}>Review language <ArrowUpRight aria-hidden="true" /></button>
          <small className="fl-story-caution"><ShieldCheck aria-hidden="true" /> A decision aid, not an infallible or final judgement.</small>
        </div>

        <div ref={hateSceneRef} className="fl-story-scene fl-story-scene-harm" aria-label="Illustration of the same reader carrying the post to a laptop for a contextual hate speech review">
          <svg className="fl-scene-route fl-scene-route-harm" viewBox="0 0 1000 800" preserveAspectRatio="none" aria-hidden="true"><path className="fl-route-desktop" d="M180 500 C245 405 295 410 330 475 S375 535 340 490" /><path className="fl-route-mobile" d="M90 480 C125 525 145 570 150 610 S175 650 165 620" /></svg>
          <div className="fl-scene-topline"><span>ILLUSTRATIVE SCENARIO</span><span>CONTEXT REVIEW / 02</span></div>
          <div className="fl-comment"><span className="fl-comment-avatar">A</span><span><b>Illustrative comment / {String((storySampleIndex % HATE_STORY_EXAMPLES.length) + 1).padStart(2, "0")}</b><small>{currentHateSample.target} language · context review</small><em>“{hateSampleText}”</em></span><span className="fl-comment-flag">!</span></div>
          <div className="fl-story-laptop fl-hate-laptop" aria-label="Contextual language review on a laptop">
            <div className="fl-laptop-lid"><div className="fl-laptop-camera" /><div className="fl-laptop-screen">
              <div className="fl-laptop-bar"><span className="fl-mini-brand"><Search /> FactLens</span><span>LANGUAGE REVIEW</span></div>
              <label className="fl-laptop-input"><small>PASTE TEXT TO REVIEW</small><textarea rows={3} value={visibleHateText} placeholder="Text will appear here as it is pasted…" readOnly aria-label="Illustrative hate speech input on laptop" /></label>
              <div className="fl-laptop-run fl-run-harm"><span>Review language</span><ArrowRight /></div>
              <div className="fl-context-checks"><span><i /> {currentHateSample.target} target</span><span><i /> {currentHateSample.cue}</span><span><i /> Context matters</span></div>
              <div className="fl-hate-result"><span className="fl-hate-mark"><MessageSquare /></span><span><small>ILLUSTRATIVE FIRST PASS</small><b>Potentially harmful cues</b><em>Context review suggested · not a final judgement</em></span></div>
              <div className="fl-laptop-disclaimer">A decision aid, not a final judgement</div>
            </div></div><div className="fl-laptop-hinge" /><div className="fl-laptop-base"><span className="fl-laptop-keys" /><span className="fl-laptop-trackpad" /></div>
          </div>
          <div ref={hateTransferRef} className="fl-text-transfer fl-hate-transfer" aria-hidden="true"><span>“{hateSampleText.slice(0, 42)}…”</span><i /></div>
          <span className="fl-scene-coordinate">ILLUSTRATIVE REVIEW · CONTEXT MATTERS</span>
        </div>
      </article>

      <footer className="fl-story-close" data-fl-reveal>
        <div className="fl-story-brain fl-gather-icon" aria-hidden="true">
          <svg viewBox="0 0 280 190" role="presentation">
            <defs>
              <linearGradient id="flBrainFill" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#d9e2c9" /><stop offset=".48" stopColor="#86aa8d" /><stop offset="1" stopColor="#355943" /></linearGradient>
              <linearGradient id="flBrainFold" x1="0" y1="0" x2="1" y2="0"><stop stopColor="#eff0d9" stopOpacity=".88" /><stop offset="1" stopColor="#5dbb86" stopOpacity=".72" /></linearGradient>
              <filter id="flBrainGlow" x="-60%" y="-60%" width="220%" height="220%"><feGaussianBlur stdDeviation="4" result="blur" /><feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge></filter>
            </defs>
            <path className="fl-brain-stem" d="M126 128q4 16-4 29l-5 12q22 11 46 0l-5-12q-8-13-4-29" />
            <path className="fl-brain-lobe fl-brain-left" d="M140 43c-11-19-29-26-45-16-19-4-36 10-35 29-19 7-25 26-15 42-10 19 2 38 22 40 8 17 28 21 44 11 11 8 23 5 29-5Z" />
            <path className="fl-brain-lobe fl-brain-right" d="M140 43c11-19 29-26 45-16 19-4 36 10 35 29 19 7 25 26 15 42 10 19-2 38-22 40-8 17-28 21-44 11-11 8-23 5-29-5Z" />
            <path className="fl-brain-midline" d="M140 39v105" />
            <g className="fl-brain-folds">
              <path d="M116 37c-17-8-33 2-29 17 2 8 13 11 21 5m-45 8c14-9 27-1 25 10-1 8-10 11-19 10m-2 20c8-10 22-8 27 1 5 10-1 20-11 22m39-48c-12-7-24-1-23 9 1 7 8 10 15 8m-12 23c11-10 26-4 24 7-1 7-8 10-15 9" />
              <path d="M164 37c17-8 33 2 29 17-2 8-13 11-21 5m45 8c-14-9-27-1-25 10 1 8 10 11 19 10m2 20c-8-10-22-8-27 1-5 10 1 20 11 22m-39-48c12-7 24-1 23 9-1 7-8 10-15 8m12 23c-11-10-26-4-24 7 1 7 8 10 15 9" />
            </g>
            <g className="fl-brain-signals" filter="url(#flBrainGlow)">
              <path d="M57 86q30-25 53-5t31-6q24-24 78 3" />
              <path d="M71 119q23-22 47-4t43-3q22-16 43 3" />
              <circle cx="57" cy="86" r="3" /><circle cx="110" cy="81" r="3" /><circle cx="141" cy="75" r="3" /><circle cx="219" cy="78" r="3" />
              <circle cx="71" cy="119" r="3" /><circle cx="118" cy="115" r="3" /><circle cx="161" cy="112" r="3" /><circle cx="204" cy="115" r="3" />
            </g>
          </svg>
          <i className="fl-brain-orbit orbit-one" /><i className="fl-brain-orbit orbit-two" />
        </div>
        <span className="fl-story-kicker fl-gather-kicker">A SMALL PAUSE CAN CHANGE WHAT HAPPENS NEXT</span>
        <h3 aria-label="Think Critically. Share Responsibly.">{gatherChars("Think Critically.")}<br /><em>{gatherChars("Share Responsibly.", 3, 16)}</em></h3>
        <p className="fl-gather-copy">FactLens · Helping you navigate information and harmful online content with greater awareness.</p>
      </footer>
    </section>
    {createPortal(
      <div ref={walkerRef} className="fl-story-walker" aria-hidden="true">
        <svg className="fl-walker-figure" viewBox="0 0 140 240" role="presentation">
          <defs>
            <linearGradient id="flWalkerSkinShade" x1="0" y1="0" x2="1" y2=".8"><stop stopColor="#e2b393" /><stop offset=".48" stopColor="#bd8868" /><stop offset="1" stopColor="#81543f" /></linearGradient>
            <linearGradient id="flWalkerCoatShade" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#6c8a6c" /><stop offset=".5" stopColor="#496b54" /><stop offset="1" stopColor="#263e32" /></linearGradient>
            <linearGradient id="flWalkerClothShade" x1="0" y1="0" x2=".85" y2="1"><stop stopColor="#a2947e" /><stop offset=".5" stopColor="#786b58" /><stop offset="1" stopColor="#4b443b" /></linearGradient>
            <linearGradient id="flWalkerBootShade" x1="0" y1="0" x2=".8" y2="1"><stop stopColor="#a17450" /><stop offset=".42" stopColor="#604432" /><stop offset="1" stopColor="#392c25" /></linearGradient>
            <linearGradient id="flWalkerHairShade" x1="0" y1="0" x2="1" y2="1"><stop stopColor="#58483a" /><stop offset=".4" stopColor="#332c27" /><stop offset="1" stopColor="#191916" /></linearGradient>
            <radialGradient id="flWalkerGroundShade"><stop stopColor="#000" stopOpacity=".42" /><stop offset="1" stopColor="#000" stopOpacity="0" /></radialGradient>
          </defs>
          <ellipse className="fl-walker-shadow" cx="70" cy="230" rx="34" ry="6" />
          <g className="fl-walker-backpack"><path d="M42 67Q32 69 32 87v40q0 7 8 7h13V76q0-8-11-9Z" /><path d="M37 91h13M37 99h13" /></g>
          <g className="fl-walker-leg fl-walker-leg-back">
            <path className="fl-walker-trouser" d="m73 128 17 3-4 42-6 29-12 2-4-6 7-30Z" />
            <g className="fl-walker-shin"><path className="fl-walker-trouser" d="m69 168 13 3-1 34 10 17-7 6-18-15-3-8Z" /><path className="fl-walker-boot" d="m67 211 10 4 5 12 17 5q4 2 3 6H68q-7-2-6-8Z" /><path className="fl-walker-sole" d="M64 236q12 3 37 0v4H66q-4-1-2-4Z" /></g>
          </g>
          <g className="fl-walker-leg fl-walker-leg-front">
            <path className="fl-walker-trouser" d="m52 128 20 2-1 40-4 34-14 3-6-6 2-31Z" />
            <g className="fl-walker-shin"><path className="fl-walker-trouser" d="m51 169 15 2 2 36 7 17-7 7-19-14-2-9Z" /><path className="fl-walker-boot" d="m48 211 12 2 5 12 18 6q4 2 3 6H49q-8-2-6-8Z" /><path className="fl-walker-sole" d="M44 236q14 3 42 0v4H47q-5-1-3-4Z" /></g>
          </g>
          <path className="fl-walker-neck" d="M62 51h17v18H62z" />
          <path className="fl-walker-coat" d="m52 63 17-6 18 6 14 18-8 46q-22 9-50 0l-9-46Z" />
          <path className="fl-walker-shirt" d="m63 61 8 8 8-8 7 8-6 30H61l-6-30Z" />
          <path className="fl-walker-coat-seam" d="m63 65-7 39 8 15m10-54 8 39-8 15M51 88h-9m48 0h8" />
          <path className="fl-walker-coat-highlight" d="m48 78 8-8m37 8-7-8m-23 39 4 8m14-8-4 8" />
          <g className="fl-walker-arm fl-walker-arm-back">
            <path className="fl-walker-sleeve" d="m47 69-12 4-13 36 7 8 17-25 9-15Z" />
            <g className="fl-walker-forearm"><path className="fl-walker-skin" d="m24 105-7 16 5 16 8 1 5-16-4-15Z" /><path className="fl-walker-hand" d="m22 132-3 8 5 8 6-1 4-9-5-7Z" /></g>
          </g>
          <g className="fl-walker-arm fl-walker-arm-front">
            <path className="fl-walker-sleeve" d="m91 69 13 5 13 34-7 9-17-24-9-15Z" />
            <g className="fl-walker-forearm"><path className="fl-walker-skin" d="m116 105 7 16-5 16-8 1-5-16 4-15Z" /><path className="fl-walker-hand" d="m118 132 3 8-5 8-6-1-4-9 5-7Z" /></g>
          </g>
          <path className="fl-walker-collar" d="m62 59 9 10 8-10 4 5-7 11H67l-9-11Z" />
          <path className="fl-walker-ear" d="M49 38q-8-4-8 4t8 8m42-12q8-4 8 4t-8 8" />
          <path className="fl-walker-head" d="M70 15c-14 0-23 11-22 25l2 13c2 10 10 17 20 17s18-7 20-17l2-13c1-14-8-25-22-25Z" />
          <path className="fl-walker-hair" d="M48 37q-5-21 11-29 3-8 13-5 15-2 22 13 6 7 2 20l-5-5-3-11q-10 4-23-2-5 9-14 12Z" />
          <path className="fl-walker-hairline" d="M51 26q10-4 14-13 11 6 24 3" />
          <g className="fl-walker-face"><ellipse className="fl-walker-eye fl-walker-eye-left" cx="63" cy="43" rx="2.5" ry="3.3" /><ellipse className="fl-walker-eye fl-walker-eye-right" cx="78" cy="43" rx="2.5" ry="3.3" /><circle className="fl-walker-eye-glint" cx="63.7" cy="42" r=".8" /><circle className="fl-walker-eye-glint" cx="78.7" cy="42" r=".8" /><path className="fl-walker-nose" d="M70 43q-2 5 0 7" /><path className="fl-walker-cheek" d="M55 49q3 2 5 0m20 0q3 2 5 0" /><path className="fl-walker-mouth fl-mouth-neutral" d="M63 55q7 5 14 0" /><path className="fl-walker-mouth fl-mouth-happy" d="M62 53q8 13 17 0q-7 3-17 0Z" /><ellipse className="fl-walker-mouth fl-mouth-surprised" cx="70" cy="56" rx="4" ry="5" /><path className="fl-walker-mouth fl-mouth-sad" d="M62 59q8-10 16 0" /><path className="fl-walker-brow fl-brow-left" d="m59 37 7-2m7 2 7-2" /></g>
          <path className="fl-walker-strap" d="m46 70 9 4-7 45-9-3Zm48 0-8 4 7 45 9-3Z" />
          <path className="fl-walker-pocket" d="m81 99 11 2-2 15-11-2Z" />
        </svg>
      </div>,
      document.body,
    )}
    </>
  );
}

function InputScreen({ text, setText, onAnalyze, shakeKey, onOpenLive, mode, setMode, onOpenCases, caseCount, audioLang, setAudioLang, audioStatus, setAudioStatus }) {
  const [animatedPlaceholder, setAnimatedPlaceholder] = useState(INPUT_EXAMPLES[0]);
  const [inputFocused, setInputFocused] = useState(false);
  const fileInputRef = useRef(null);
  const pct = Math.min(100, (text.length / MAX_CHARS) * 100);
  const nearLimit = text.length > MAX_CHARS * 0.85;

  useEffect(() => {
    if (text || inputFocused) return undefined;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return undefined;
    let phraseIndex = 0;
    let characterCount = INPUT_EXAMPLES[0].length;
    let erasing = true;
    let timeoutId;
    const animate = () => {
      const phrase = INPUT_EXAMPLES[phraseIndex];
      if (!erasing) {
        characterCount += 1;
        setAnimatedPlaceholder(phrase.slice(0, characterCount));
        if (characterCount >= phrase.length) {
          erasing = true;
          timeoutId = window.setTimeout(animate, 1350);
        } else timeoutId = window.setTimeout(animate, 42);
        return;
      }
      characterCount -= 1;
      setAnimatedPlaceholder(phrase.slice(0, characterCount));
      if (characterCount <= 0) {
        phraseIndex = (phraseIndex + 1) % INPUT_EXAMPLES.length;
        erasing = false;
        timeoutId = window.setTimeout(animate, 350);
      } else timeoutId = window.setTimeout(animate, 24);
    };
    timeoutId = window.setTimeout(animate, 1350);
    return () => window.clearTimeout(timeoutId);
  }, [text, inputFocused]);

  useEffect(() => {
    const targets = document.querySelectorAll("[data-fl-reveal]");
    if (!("IntersectionObserver" in window)) {
      targets.forEach((target) => target.classList.add("is-visible"));
      return undefined;
    }
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.target.classList.contains("fl-story-close")) {
          entry.target.classList.toggle("is-visible", entry.isIntersecting);
          return;
        }
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-visible");
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -7% 0px" });
    targets.forEach((target) => observer.observe(target));
    return () => observer.disconnect();
  }, []);

  // Live Audio Speech Recognition State
  const [isRecording, setIsRecording] = useState(false);
  const remoteRecording = !isRecording && /Microphone Active|Microphone active|مائیک فعال ہے/i.test(audioStatus);
  const [audioPlayback, setAudioPlayback] = useState(null);
  const audioPlaybackUrlRef = useRef("");
  const [uploadedAudioName, setUploadedAudioName] = useState(null);
  const [audioBusy, setAudioBusy] = useState(false);
  const [recordingSeconds, setRecordingSeconds] = useState(0);

  const clearAudioPlayback = () => {
    if (audioPlaybackUrlRef.current) URL.revokeObjectURL(audioPlaybackUrlRef.current);
    audioPlaybackUrlRef.current = "";
    setAudioPlayback(null);
  };

  const setAudioPlaybackFromBlob = (blob, name) => {
    if (audioPlaybackUrlRef.current) URL.revokeObjectURL(audioPlaybackUrlRef.current);
    const url = URL.createObjectURL(blob);
    audioPlaybackUrlRef.current = url;
    setAudioPlayback({ url, name });
  };

  useEffect(() => () => {
    if (audioPlaybackUrlRef.current) URL.revokeObjectURL(audioPlaybackUrlRef.current);
  }, []);

  useEffect(() => {
    if (!isRecording) return undefined;
    const timer = window.setInterval(() => setRecordingSeconds((seconds) => seconds + 1), 1000);
    return () => window.clearInterval(timer);
  }, [isRecording]);
  const audioClock = (seconds) => `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;

  // Neural Whisper Recording Engine:
  // Using MediaRecorder -> Faster-Whisper on backend for BOTH English and Urdu.
  // This completely eliminates the browser Web Speech API bug where English words
  // stutter and repeat ("Parisparisparis isparis is theparis...").
  const isRecordingRef = useRef(false);
  const baseTextRef = useRef("");
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);

  // Start MediaRecorder for high-fidelity audio capture (English & Urdu)
  const startMediaRecorder = async () => {
    try {
      if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
        setAudioStatus("Microphone access needs HTTPS on your phone. This local Wi-Fi address uses HTTP, which the browser blocks for recording.");
        return;
      }
      clearAudioPlayback();
      setUploadedAudioName(null);
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioChunksRef.current = [];
      const recorder = new MediaRecorder(stream);

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) {
          audioChunksRef.current.push(e.data);
        }
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((track) => track.stop());
        setAudioBusy(true);
        setAudioStatus("Recording ready. Preparing your transcript…");
        const audioType = recorder.mimeType || audioChunksRef.current.find((chunk) => chunk.type)?.type || "audio/webm";
        const audioBlob = new Blob(audioChunksRef.current, { type: audioType });
        setAudioPlaybackFromBlob(audioBlob, "Live microphone recording");
        if (audioBlob.size < 1000) {
          setAudioBusy(false);
          setAudioStatus("Recording was too short. Please speak clearly and try again.");
          return;
        }

        const isUrdu = audioLang === "ur-PK";
        const isMixed = audioLang === "mixed";
        const targetLang = isUrdu ? "ur" : isMixed ? "auto" : "en";
        const filename = isUrdu ? "live_mic_urdu.wav" : isMixed ? "live_mic_mixed.wav" : "live_mic_english.wav";

        setAudioStatus(
          isUrdu
            ? "Transcribing Urdu recording via Faster Whisper..."
            : isMixed
              ? "Detecting English and Urdu in your recording via Faster Whisper..."
              : "Transcribing English recording via Faster Whisper..."
        );

        const reader = new FileReader();
        reader.onloadend = async () => {
          try {
            const base64Audio = String(reader.result).split(",")[1];
            const resp = await fetch(`${API_BASE}/api/transcribe`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({
                filename: filename,
                language: targetLang,
                audio_base64: base64Audio,
              }),
            });

            if (resp.ok) {
              const data = await resp.json();
              if (data.transcription && data.transcription.trim()) {
                const cleanText = data.transcription.trim();
                setText((prev) => {
                  const prefix = prev.trim() ? prev.trim() + " " : "";
                  const updated = (prefix + cleanText).slice(0, MAX_CHARS);
                  return updated;
                });
                setAudioStatus(
                  isUrdu
                    ? "Urdu speech transcribed cleanly via Faster Whisper!"
                    : isMixed
                      ? "Mixed English and Urdu speech transcribed via Faster Whisper!"
                      : "English speech transcribed cleanly via Faster Whisper!"
                );
              } else {
                setAudioStatus("Whisper detected low volume or silence in the recording.");
              }
              setAudioBusy(false);
            } else {
              setAudioBusy(false);
              setAudioStatus("Server transcription error. Please try again.");
            }
          } catch (e) {
            setAudioBusy(false);
            console.error("Whisper live mic transcribe error:", e);
            setAudioStatus("Transcription error: " + (e.message || "Network issue"));
          }
        };
        reader.readAsDataURL(audioBlob);
      };

      recorder.start();
      mediaRecorderRef.current = recorder;
      isRecordingRef.current = true;
      setIsRecording(true);
      setRecordingSeconds(0);
      setAudioStatus(
        audioLang === "ur-PK"
          ? "مائیک فعال ہے... براہ کرم بولیں (مکمل ہونے پر Stop دبائیں)"
          : audioLang === "mixed"
            ? "Microphone active: Speak in English and Urdu, then click Stop Mic"
            : "Microphone Active: Speak clearly, then click Stop Mic when finished"
      );
    } catch (err) {
      setAudioBusy(false);
      console.error("Microphone access failed:", err);
      if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
        setAudioStatus("Microphone permission was denied. Allow it for FactLens in your browser and device settings, then try again.");
      } else if (err.name === "NotFoundError" || err.name === "DevicesNotFoundError") {
        setAudioStatus("No microphone was found on this device.");
      } else {
        setAudioStatus(`Microphone access failed${err.name ? ` (${err.name})` : ""}: ${err.message || "Check browser microphone permissions and try again."}`);
      }
    }
  };

  const stopMediaRecorder = () => {
    isRecordingRef.current = false;
    setIsRecording(false);
    setAudioBusy(true);
    setAudioStatus("Recording stopped. Preparing your transcript…");
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
    }
  };

  const toggleRecording = () => {
    baseTextRef.current = text.trim();
    if (isRecording) {
      stopMediaRecorder();
    } else {
      startMediaRecorder();
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setAudioPlaybackFromBlob(file, file.name);
    setUploadedAudioName(file.name);
    setAudioBusy(true);
    setAudioStatus(`Uploading & transcribing "${file.name}" using Faster Whisper...`);

    const reader = new FileReader();
    reader.onload = async () => {
      try {
        const base64Audio = reader.result ? String(reader.result).split(",")[1] : null;
        const resp = await fetch(`${API_BASE}/api/transcribe`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            filename: file.name,
            language: audioLang === "ur-PK" ? "ur" : (audioLang === "en-US" ? "en" : "auto"),
            audio_base64: base64Audio,
          }),
        });

        if (!resp.ok) {
          const errData = await resp.json().catch(() => ({}));
          throw new Error(errData.detail || `Server returned ${resp.status}`);
        }

        const data = await resp.json();
        if (data.transcription && data.transcription.trim()) {
          const cleanText = data.transcription.trim();
          setText((previous) => `${previous.trim()}${previous.trim() ? "\n\n" : ""}${cleanText}`.slice(0, MAX_CHARS));
          setAudioStatus(`Transcribed via ${data.source} (${data.detected_language.toUpperCase()}, conf: ${data.confidence}): "${file.name}"`);
        } else {
          setAudioStatus("Whisper detected silence or unintelligible speech in this audio clip.");
        }
        setAudioBusy(false);
      } catch (err) {
        setAudioBusy(false);
        console.error("Whisper transcription error:", err);
        setAudioStatus("Transcription error: " + (err.message || "Failed to transcribe audio."));
      }
    };
    reader.onerror = () => {
      setAudioBusy(false);
      setAudioStatus("Error reading audio file from disk.");
    };
    reader.readAsDataURL(file);
  };

  const [pipelineTab, setPipelineTab] = useState("fact");
  const textareaRef = useRef(null);

  const handleNavAction = useCallback((action) => {
    if (!action) return;
    if (action === "live") {
      onOpenLive?.();
      return;
    }
    if (action === "scroll:faq") {
      document.getElementById("faq-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    if (action.startsWith("pipeline:")) {
      setPipelineTab(action.split(":")[1]);
      document.getElementById("pipeline-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
      return;
    }
    if (action.startsWith("sample:")) {
      const exId = action.split(":")[1];
      const found = EXAMPLES.find((e) => e.id === exId);
      if (found) {
        setText(found.text);
        document.getElementById("analyzer-box")?.scrollIntoView({ behavior: "smooth", block: "center" });
        setTimeout(() => textareaRef.current?.focus(), 350);
      }
      return;
    }
    if (action === "scroll:analyzer") {
      document.getElementById("analyzer-box")?.scrollIntoView({ behavior: "smooth", block: "center" });
      setTimeout(() => textareaRef.current?.focus(), 350);
    } else if (action === "scroll:samples") {
      document.getElementById("samples-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
    } else if (action === "scroll:pipeline") {
      document.getElementById("pipeline-section")?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [onOpenLive, setText]);

  return (
    <div
       className="fl-page-enter min-h-screen flex flex-col relative overflow-x-clip"
      style={{ backgroundColor: C.paper }}
    >
      {/* Editorial navigation, leaving the evidence scene uninterrupted. */}
      <MegaMenuNav onAction={handleNavAction} onOpenCases={onOpenCases} caseCount={caseCount} />

      <main className="fl-home-main w-full px-5 sm:px-8 xl:px-12 2xl:px-16 pt-14 pb-24 relative z-10">
        <Suspense fallback={<section className="fl-evidence-journey fl-journey-loading" aria-label="Opening the evidence journey"><div className="fl-journey-loading-stage"><i aria-hidden="true" /><span>Opening the evidence journey</span></div></section>}>
          <EvidenceJourney
            onAnalyze={() => document.getElementById("analyzer-box")?.scrollIntoView({ behavior: "smooth", block: "center" })}
            onOpenLive={onOpenLive}
          />
        </Suspense>
        <section className="fl-opening-investigation fl-lens-screen" aria-label="FactLens lens review scene">
          <CinematicStage><HeroRun /></CinematicStage>
        </section>

        <FactLensStorySection
          onFactStory={() => {
            setText("Refugees from that country arrived last year. They're all criminals who should be sent back.");
            document.getElementById("analyzer-box")?.scrollIntoView({ behavior: "smooth", block: "center" });
            window.setTimeout(() => textareaRef.current?.focus(), 450);
          }}
          onHateStory={() => {
            setText("Refugees from that country arrived last year. They're all criminals who should be sent back.");
            document.getElementById("analyzer-box")?.scrollIntoView({ behavior: "smooth", block: "center" });
            window.setTimeout(() => textareaRef.current?.focus(), 450);
          }}
        />

        <section className="fl-proof-rail mt-10 mb-2" aria-label="How FactLens builds a verdict" data-fl-reveal>
          <div className="fl-proof-heading">
            <div>
              <span>THE RECEIPT METHOD · A VERDICT IN THREE LENSES</span>
              <h2><span className="fl-heading-icon" aria-hidden="true"><ShieldCheck /></span><span>Every verdict leaves a trail.</span></h2>
              <p>Follow a claim from its first reading to a clear evidence backed decision.</p>
            </div>
            <div className="fl-proof-stamp"><span className="fl-proof-stamp-orbit"><ShieldCheck /></span><span><small>FACTLENS METHOD</small><b>Traceable by design</b></span></div>
          </div>
          <div className="fl-proof-steps">
            <svg className="fl-proof-route" viewBox="0 0 1000 270" preserveAspectRatio="none" aria-hidden="true">
              <path className="fl-proof-route-base" d="M 165 42 C 315 42 350 105 500 105 C 650 105 685 42 835 42" />
              <path className="fl-proof-route-flow" d="M 165 42 C 315 42 350 105 500 105 C 650 105 685 42 835 42" />
            </svg>
            <button className="fl-proof-step" type="button" onClick={() => document.getElementById("analyzer-box")?.scrollIntoView({ behavior: "smooth", block: "center" })}>
              <span className="fl-proof-step-top"><span className="fl-proof-number">01</span><span className="fl-proof-icon"><FileText /></span><span className="fl-proof-face is-reader" aria-hidden="true"><LensMascot mood="thinking" colorA="#E7C879" colorB="#A77B35" size={28} bowtie={false} circular /></span><span className="fl-proof-step-label">READ</span></span>
              <span className="fl-proof-copy"><strong>Find the claim</strong><small>Separate verifiable facts from opinion and harmful language.</small></span>
              <span className="fl-proof-bottom"><span>CLAIM PARSING</span><ArrowUpRight /></span>
              <span className="fl-proof-geometry fl-proof-geometry-circle" aria-hidden="true" />
            </button>
            <button className="fl-proof-step" type="button" onClick={() => { setPipelineTab("fact"); document.getElementById("pipeline-section")?.scrollIntoView({ behavior: "smooth", block: "start" }); }}>
              <span className="fl-proof-step-top"><span className="fl-proof-number">02</span><span className="fl-proof-icon"><Database /></span><span className="fl-proof-face is-tracer" aria-hidden="true"><LensMascot mood="unsure" colorA="#E5A878" colorB="#B55F45" size={28} bowtie={false} circular /></span><span className="fl-proof-step-label">TRACE</span></span>
              <span className="fl-proof-copy"><strong>Follow the evidence</strong><small>Retrieve source passages and compare what the record says.</small></span>
              <span className="fl-proof-bottom"><span>EVIDENCE RETRIEVAL</span><ArrowUpRight /></span>
              <span className="fl-proof-geometry fl-proof-geometry-diamond" aria-hidden="true" />
            </button>
            <button className="fl-proof-step" type="button" onClick={() => { setPipelineTab("hate"); document.getElementById("pipeline-section")?.scrollIntoView({ behavior: "smooth", block: "start" }); }}>
              <span className="fl-proof-step-top"><span className="fl-proof-number">03</span><span className="fl-proof-icon"><ShieldCheck /></span><span className="fl-proof-face is-reviewer" aria-hidden="true"><LensMascot mood="happy" colorA="#9DD9A5" colorB="#39845C" size={28} bowtie={true} circular /></span><span className="fl-proof-step-label">REVIEW</span></span>
              <span className="fl-proof-copy"><strong>Read the full context</strong><small>Check language carefully before showing a measured verdict.</small></span>
              <span className="fl-proof-bottom"><span>CONTEXT REVIEW</span><ArrowUpRight /></span>
              <span className="fl-proof-geometry fl-proof-geometry-ring" aria-hidden="true" />
            </button>
          </div>
        </section>

        <div
          id="analyzer-box"
          className={`fl-input-card mt-12 rounded-2xl overflow-hidden ${shakeKey ? "fl-shake" : ""}`}
          data-fl-reveal
          style={{ backgroundColor: C.paperRaised, border: `1px solid ${C.lineStrong}`, animationDelay: "0.2s" }}
        >
          <div className="fl-investigation-prompt">
            <span className="fl-investigation-index">01 <i /> YOUR QUESTION</span>
            <div><h2>Start with what you are unsure about.</h2><p>Paste or say a claim, or a phrase you want reviewed. FactLens checks evidence and language context in English or Urdu.</p></div>
            <span className="fl-investigation-emblem" aria-hidden="true"><Search /><i /></span>
          </div>
          {/* Dark Audio Input Header */}
          <div className="flex flex-wrap items-center justify-between gap-2.5 px-4 sm:px-5 py-3 border-b" style={{ backgroundColor: C.paperSoft, borderColor: C.line }}>
            <div className="flex items-center gap-2 min-w-0">
              <span className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider font-mono" style={{ color: C.inkSoft }}>
                <Volume2 className="w-3.5 h-3.5 shrink-0" style={{ color: C.brand }} />
                <span className="truncate">Audio Input</span>
              </span>
              {(isRecording || remoteRecording) && (
                <span className="fl-audio-recording-badge">
                  <span className="fl-audio-live-dot" /> {remoteRecording ? "RECORDING ON LINKED DEVICE" : "RECORDING"} {isRecording && <b>{audioClock(recordingSeconds)}</b>}
                </span>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={audioLang}
                onChange={(e) => setAudioLang(e.target.value)}
                disabled={isRecording || audioBusy}
                className="fl-select"
              >
                <option value="en-US">English</option>
                <option value="ur-PK">اردو (Urdu)</option>
                <option value="mixed">English + Urdu (Mixed)</option>
              </select>

              <button
                type="button"
                onClick={toggleRecording}
                disabled={(audioBusy && !isRecording) || remoteRecording}
                className={`fl-btn fl-audio-action px-3 py-1 text-xs font-semibold ${isRecording ? "is-recording" : ""}`}
                style={isRecording ? { backgroundColor: C.refuted, color: "#fff", borderColor: C.refuted } : {}}
                title={remoteRecording ? "Audio is recording on another connected device" : isRecording ? "Stop live recording" : "Start live voice dictation"}
              >
                {isRecording ? <Square className="w-3 h-3 fill-current" /> : remoteRecording ? <Radio className="w-3.5 h-3.5" /> : audioBusy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Mic className="w-3.5 h-3.5" style={{ color: C.brand }} />}
                <span>{isRecording ? "Stop recording" : remoteRecording ? "Recording elsewhere" : audioBusy ? "Transcribing" : "Record speech"}</span>
              </button>

              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={isRecording || audioBusy}
                className="fl-btn px-3 py-1 text-xs font-semibold"
                title="Upload audio clip (.mp3, .wav, .m4a)"
              >
                <Upload className="w-3.5 h-3.5" style={{ color: C.inkSoft }} />
                <span>Upload</span>
              </button>
              <input
                ref={fileInputRef}
                type="file"
                accept="audio/*"
                onChange={handleFileUpload}
                disabled={isRecording || audioBusy}
                className="hidden"
              />
            </div>
          </div>

          {(audioStatus || isRecording) && (
            <div className={`fl-audio-status ${isRecording ? "is-recording" : audioBusy ? "is-busy" : ""}`} role="status" aria-live="polite">
              <span className="fl-audio-status-icon">{isRecording ? <Mic className="w-4 h-4" /> : audioBusy ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}</span>
              <span className="fl-audio-status-copy"><b>{isRecording ? "Listening to your voice" : audioBusy ? "Preparing transcript" : uploadedAudioName ? "Audio transcription" : "Microphone transcription"}</b><small>{audioStatus}</small></span>
              {isRecording && <span className="fl-audio-wave" aria-hidden="true">{Array.from({ length: 18 }, (_, index) => <i key={index} style={{ "--bar-index": index }} />)}</span>}
              {uploadedAudioName && !isRecording && <span className="fl-audio-filename" title={uploadedAudioName}>{uploadedAudioName}</span>}
            </div>
          )}

          {audioPlayback && !isRecording && (
            <div className="fl-audio-playback">
              <span className="fl-audio-playback-icon"><Volume2 className="w-4 h-4" /></span>
              <span className="fl-audio-playback-label"><b>Listen to audio</b><small title={audioPlayback.name}>{audioPlayback.name}</small></span>
              <audio controls preload="metadata" src={audioPlayback.url} aria-label={`Play back ${audioPlayback.name}`} />
            </div>
          )}

          <textarea
            ref={textareaRef}
            value={text}
            onChange={(e) => { setAnimatedPlaceholder(""); setText(e.target.value.slice(0, MAX_CHARS)); }}
            onFocus={() => { setAnimatedPlaceholder(""); setInputFocused(true); }}
            onBlur={() => setInputFocused(false)}
            onKeyDown={(e) => { if ((e.metaKey || e.ctrlKey) && e.key === "Enter") onAnalyze(text); }}
            placeholder={inputFocused || text ? "Paste or type a claim to check…" : (animatedPlaceholder || INPUT_EXAMPLES[0])}
            aria-label="Enter a claim to fact check or text to review for hate speech"
            rows={5}
            className="fl-animated-input w-full resize-none px-5 py-4 bg-transparent focus:outline-none text-base leading-relaxed"
            style={{ color: C.ink, fontFamily: BODY }}
          />
          <div className="flex items-center justify-between px-5 py-3 gap-3" style={{ borderTop: `1px solid ${C.line}`, backgroundColor: C.paperSoft }}>
            <div className="flex items-center gap-3 min-w-0">
              <div className="flex items-center gap-0.5 p-0.5 rounded-full shrink-0" style={{ backgroundColor: C.paperDeep, border: `1px solid ${C.line}` }} role="group" aria-label="Retrieval mode">
                {[
                  { id: "baseline", label: "Baseline", hint: "Local corpora and Wikipedia only, as before" },
                  { id: "enhanced", label: "Enhanced", hint: "Also query GDELT coverage and Google Fact Check Tools for factual claims" },
                ].map((option) => (
                  <button
                    key={option.id}
                    type="button"
                    onClick={() => setMode(option.id)}
                    title={option.hint}
                    aria-pressed={mode === option.id}
                    className="px-2.5 py-1 rounded-full text-[11px] font-bold"
                    style={{
                      fontFamily: MONO,
                      color: mode === option.id ? C.ink : C.inkFaint,
                      backgroundColor: mode === option.id ? C.paperRaised : "transparent",
                      border: `1px solid ${mode === option.id ? C.lineStrong : "transparent"}`,
                      transition: "background-color 0.15s ease, color 0.15s ease",
                    }}
                  >
                    {option.label}
                  </button>
                ))}
              </div>
              <div className="hidden sm:flex items-center gap-1.5">
                <div className="w-16 h-1.5 rounded-full overflow-hidden" style={{ backgroundColor: C.paperDeep }}>
                  <div className="h-full rounded-full" style={{ width: `${pct}%`, backgroundColor: nearLimit ? C.brand : C.lineStrong, transition: "width 0.15s ease, background-color 0.2s ease" }} />
                </div>
              </div>
              <span className="text-xs shrink-0" style={{ color: nearLimit ? C.brand : C.inkFaint, fontFamily: MONO }}>{text.length}/{MAX_CHARS}</span>
              <span className="hidden md:flex items-center gap-1 text-xs shrink-0" style={{ color: C.inkFaint, fontFamily: BODY }}>
                <span className="fl-kbd"><Command className="w-2.5 h-2.5" />↵</span> to analyze
              </span>
            </div>
            <button
              onClick={() => onAnalyze(text)}
              disabled={!text.trim()}
              className="fl-btn-primary fl-shine-btn px-5 py-2.5 text-sm font-bold shrink-0"
              style={{ fontFamily: DISPLAY }}
            >
              Analyze it
              <ArrowUpRight className="w-4 h-4" strokeWidth={2.5} />
            </button>
          </div>
        </div>

        <p className="mt-2 text-[11px]" style={{ color: C.inkFaint, fontFamily: BODY }}>
          {mode === "enhanced"
            ? "Enhanced mode adds GDELT coverage and Google Fact Check lookups to local evidence. A clear published rating can change a verdict. Two independent, strongly aligned GDELT headlines can add a provisional result; open the linked articles to review the full reporting."
            : "Baseline mode uses local corpora and optional Wikipedia only. No online services are contacted."}
        </p>

        <section id="samples-section" className="mt-16" data-fl-reveal>
          <div className="flex items-center gap-2 mb-4">
            <Sparkles className="w-4 h-4" style={{ color: C.brand }} />
            <span className="text-sm font-semibold" style={{ color: C.ink, fontFamily: BODY }}>Try a sample instead</span>
          </div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {EXAMPLES.map((ex) => {
              const Icon = EXAMPLE_ICON[ex.id] || Sparkles;
              const dot = CATEGORY_COLOR[ex.kind];
              return (
                <button
                  key={ex.id}
                  onClick={() => onAnalyze(ex.text, ex.id)}
                  className="fl-sample-card fl-tilt-card text-left p-5 rounded-xl"
                  style={{ backgroundColor: C.paperRaised, border: `1px solid ${C.lineStrong}` }}
                >
                  <div className="flex items-center justify-between gap-2 mb-2.5">
                    <div className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: dot }} />
                      <Field>{ex.kind === "factcheck" ? "fact check" : "hate speech"}</Field>
                    </div>
                    <Icon className="w-4 h-4" style={{ color: C.inkFaint }} />
                  </div>
                  <p className="text-sm font-bold mb-0.5" style={{ color: C.ink, fontFamily: BODY }}>{ex.label}</p>
                  <p className="text-xs mb-2.5" style={{ color: C.inkFaint, fontFamily: BODY }}>{ex.sub}</p>
                  <p className="text-sm leading-snug line-clamp-2" style={{ color: C.inkSoft, fontFamily: BODY }}>{ex.text}</p>
                </button>
              );
            })}
          </div>
        </section>

        <PipelineSection activeTab={pipelineTab} onTabChange={setPipelineTab} />
        <MascotMoodStrip />
        <InteractiveShowcase onLoadExample={(txt) => {
          setText(txt);
          document.getElementById("analyzer-box")?.scrollIntoView({ behavior: "smooth", block: "center" });
          setTimeout(() => textareaRef.current?.focus(), 350);
        }} />
        <FaqSection />
      </main>
      <DeveloperFooter />
    </div>
  );
}

const FAQ_ITEMS = [
  {
    q: "What does FactLens do?",
    a: "FactLens is a bilingual (English & Urdu) dual lens system. It checks claims against local corpora and optional Wikipedia evidence, and separately flags hate or offensive language with the targeted group and cue words.",
  },
  {
    q: "How does live video fact checking work?",
    a: "When you upload a video, FactLens streams the audio, cuts speech at natural pauses, transcribes each Urdu utterance with Faster Whisper, and runs the same fact checking pipeline in parallel. Hearing, transcription, and claim checking overlap so verdicts keep pace with what is being spoken.",
  },
  {
    q: "Which languages are supported?",
    a: "You can paste or dictate English or Urdu. Urdu is translated for the verification models while the interface keeps bilingual labels and typography suited to Nastaliq. Live video can detect English or Urdu automatically, or you can pin one language before you start.",
  },
  {
    q: "Where does the evidence come from?",
    a: "Hybrid retrieval mixes BM25Plus lexical search with BGE semantic embeddings over FEVER, SciFact, AVeriTeC and an Urdu news corpus. If local evidence is inconclusive, an optional Wikipedia fallback can be used.",
  },
  {
    q: "Does FactLens treat opinions as facts?",
    a: "No. The claim extractor separates facts, opinions, questions and fragments. Opinions are labelled and skipped by the verifier so only checkable statements receive Supported / Refuted / Not Enough Evidence verdicts.",
  },
  {
    q: "Is hate speech detection part of the same pipeline?",
    a: "Hate speech runs as a parallel lens on the same text. It classifies Hate / Offensive / Normal, surfaces the likely target group, and highlights cue words, shown beside the fact check case file rather than mixed into claim verdicts.",
  },
  {
    q: "Can I use my microphone?",
    a: "Yes. On the home analyzer, Live Mic records audio in the browser and sends it to Faster Whisper for clean English or Urdu transcription into the text box. For continuous speech and verification while watching media, use Live video check.",
  },
  {
    q: "Who built FactLens?",
    a: "FactLens is a Final Year Project at FAST NUCES Islamabad, built by Irha Kazmi, Areesha Hussain, and Shaheera Kashif.",
  },
];

function FaqSection() {
  const [open, setOpen] = useState(0);
  return (
    <section id="faq-section" className="mt-20" data-fl-reveal>
      <div className="flex items-end justify-between gap-4 mb-6">
        <div>
          <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider mb-2" style={{ color: C.brandInk, fontFamily: MONO }}>
            <HelpCircle className="w-3.5 h-3.5" />
            Questions & answers
          </div>
          <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight" style={{ color: C.ink, fontFamily: DISPLAY }}>
            Frequently asked
          </h2>
          <p className="mt-2 text-sm max-w-xl" style={{ color: C.inkSoft, fontFamily: BODY }}>
            Quick answers about verification, live video, languages and how Team FactLens designed the dual lens pipeline.
          </p>
        </div>
      </div>
      <div className="space-y-2.5">
        {FAQ_ITEMS.map((item, index) => {
          const isOpen = open === index;
          return (
            <div
              key={item.q}
              className="rounded-2xl overflow-hidden fl-tilt-card"
              style={{ backgroundColor: C.paperRaised, border: `1px solid ${isOpen ? C.brand : C.lineStrong}` }}
            >
              <button
                type="button"
                onClick={() => setOpen(isOpen ? -1 : index)}
                className="w-full flex items-center justify-between gap-4 px-5 py-4 text-left"
              >
                <span className="text-sm sm:text-base font-bold" style={{ color: C.ink, fontFamily: BODY }}>{item.q}</span>
                <span
                  className="shrink-0 w-8 h-8 rounded-full inline-flex items-center justify-center transition-transform duration-300"
                  style={{
                    backgroundColor: isOpen ? C.brandSoft : C.paperSoft,
                    color: isOpen ? C.brandInk : C.inkFaint,
                    transform: isOpen ? "rotate(45deg)" : "none",
                  }}
                >
                  <Plus className="w-4 h-4" />
                </span>
              </button>
              {isOpen && (
                <div className="px-5 pb-5 text-sm leading-relaxed fl-expand" style={{ color: C.inkSoft, fontFamily: BODY }}>
                  {item.a}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}


const FACT_PIPELINE = [
  ["Language detection", "Detects English or Urdu. Urdu is translated to English for processing."],
  ["Coreference resolution", "Replaces pronouns with the nouns they refer to (LingMessCoref)."],
  ["Claim extraction", "Splits the text into sentences and separates facts, opinions, questions and fragments. The words decide, not the punctuation."],
  ["Claim decomposition", "Breaks compound sentences into single claims that can be checked on their own."],
  ["Evidence retrieval", "Hybrid search with BM25Plus and BGE embeddings over FEVER, SciFact, AVeriTeC and an Urdu news corpus."],
  ["Verification", "A DeBERTa v3 NLI model decides Supported, Refuted or Not Enough Evidence for each claim."],
  ["Verdict and output", "Combines the claim results into one verdict with confidence and evidence, in English and Urdu."],
];

const HATE_PIPELINE = [
  ["Data preparation", "HateXplain, HateCheck and Urdu data in one schema.", true],
  ["Duplicate and label check", "Remove leakage between train and test.", false],
  ["Classifier", "Multilingual transformer: Hate, Offensive or Normal.", false],
  ["Target group and cues", "Who is targeted and which words drove the decision.", false],
  ["HateCheck evaluation", "Test negation, quoted slurs and neutral group mentions.", false],
  ["Case file integration", "Run per sentence and show beside the fact check.", false],
];

function PipelineSection({ activeTab = "fact", onTabChange }) {
  const sectionRef = useRef(null);
  const [scrollProgress, setScrollProgress] = useState(0);

  useEffect(() => {
    let raf = 0;
    const update = () => {
      const el = sectionRef.current;
      if (!el) return;
      const rect = el.getBoundingClientRect();
      const vh = window.innerHeight || 800;
      // Let the route travel through the full section instead of completing as soon as it enters view.
      const raw = (vh * 0.82 - rect.top) / (rect.height + vh * 0.52);
      const clamped = Math.max(0, Math.min(1, raw));
      setScrollProgress(clamped);
    };
    const onScroll = () => {
      cancelAnimationFrame(raf);
      raf = requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, []);

  const isFact = activeTab === "fact";
  const steps = isFact ? FACT_PIPELINE : HATE_PIPELINE;
  const total = steps.length;
  const activeStepIndex = Math.min(total - 1, Math.floor(scrollProgress * total));
  const currentAccent = isFact || activeStepIndex === 0 ? C.supported : C.warn;
  const currentAccentSoft = isFact || activeStepIndex === 0 ? C.supportedSoft : C.warnSoft;
  const routePoints = steps.map((_, index) => ({
    x: 108 + 34 * Math.sin((index / Math.max(1, total - 1)) * Math.PI * 2),
    y: ((index + 0.5) / total) * 700,
  }));
  const routePath = routePoints.reduce((path, point, index) => {
    if (index === 0) return `M ${point.x} ${point.y}`;
    const previous = routePoints[index - 1];
    const midY = (previous.y + point.y) / 2;
    return `${path} C ${previous.x} ${midY}, ${point.x} ${midY}, ${point.x} ${point.y}`;
  }, "");
  const routeProgress = scrollProgress * Math.max(0, total - 1);
  const routeSegment = Math.min(Math.max(0, total - 2), Math.floor(routeProgress));
  const routeT = total > 1 ? routeProgress - routeSegment : 0;
  const routeStart = routePoints[routeSegment] || routePoints[0];
  const routeEnd = routePoints[Math.min(routeSegment + 1, total - 1)] || routeStart;
  const routeMidY = (routeStart.y + routeEnd.y) / 2;
  const bezier = (a, b, c, d, t) => ((1 - t) ** 3 * a) + (3 * (1 - t) ** 2 * t * b) + (3 * (1 - t) * t ** 2 * c) + (t ** 3 * d);
  const lensPoint = total > 1 ? {
    x: bezier(routeStart.x, routeStart.x, routeEnd.x, routeEnd.x, routeT),
    y: bezier(routeStart.y, routeMidY, routeMidY, routeEnd.y, routeT),
  } : (routePoints[0] || { x: 108, y: 350 });
  const lensStepTitle = steps[activeStepIndex]?.[0] || "Evidence review";

  return (
    <section
      id="pipeline-section"
      ref={sectionRef}
      data-fl-reveal
      className="mt-24 pt-12 pb-8 relative rounded-3xl overflow-hidden px-5 sm:px-8"
      style={{
        border: `1px solid ${C.lineStrong}`,
        background: "linear-gradient(180deg, var(--fl-paper-raised) 0%, var(--fl-paper-soft) 100%)",
        boxShadow: C.shadowLg,
      }}
    >
      {/* Ambient sage-to-army green glow */}
      <div
        className="pointer-events-none absolute -top-20 -left-20 w-80 h-80 rounded-full blur-[110px]"
        style={{
          background: "radial-gradient(circle, rgba(88, 129, 87, 0.35), transparent 70%)",
          opacity: 0.35 + scrollProgress * 0.55,
          transform: `scale(${0.85 + scrollProgress * 0.3})`,
          transition: "transform 0.15s ease-out",
        }}
        aria-hidden="true"
      />
      <div
        className="pointer-events-none absolute -bottom-24 -right-16 w-96 h-96 rounded-full blur-[120px]"
        style={{
          background: "radial-gradient(circle, rgba(132, 169, 140, 0.28), transparent 70%)",
          opacity: 0.25 + scrollProgress * 0.6,
          transform: `scale(${0.8 + scrollProgress * 0.35})`,
          transition: "transform 0.15s ease-out",
        }}
        aria-hidden="true"
      />

      {/* Header + Interactive Pipeline Switcher */}
      <div className="relative z-10 flex flex-col md:flex-row md:items-end justify-between gap-5 mb-8">
        <div>
          <div className="flex items-center gap-2 mb-2">
            <Settings2 className="w-4 h-4" style={{ color: C.brand }} />
            <span className="text-xs font-bold uppercase tracking-widest" style={{ color: C.brandInk, fontFamily: MONO }}>
              How FactLens Works
            </span>
          </div>
          <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight" style={{ color: C.ink, fontFamily: DISPLAY }}>
            From a raw claim to a verified receipt.
          </h2>
          <p className="text-sm mt-1.5 max-w-xl" style={{ color: C.inkSoft, fontFamily: BODY }}>
            Scroll to expand the pipeline trace. Every claim passes through several retrieval stages, NLI scoring, and contextual harm checks.
          </p>
        </div>

        <div
          className="inline-flex p-1 rounded-xl shrink-0 self-start"
          style={{ backgroundColor: C.paperSoft, border: `1px solid ${C.lineStrong}` }}
        >
          <button
            type="button"
            onClick={() => onTabChange?.("fact")}
            className="px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all"
            style={{
              backgroundColor: isFact ? C.brand : "transparent",
              color: isFact ? C.onBrand : C.inkSoft,
              fontFamily: BODY,
            }}
          >
            Fact Verification • Active
          </button>
          <button
            type="button"
            onClick={() => onTabChange?.("hate")}
            className="px-3.5 py-1.5 rounded-lg text-xs font-bold transition-all"
            style={{
              backgroundColor: !isFact ? C.warn : "transparent",
              color: !isFact ? C.onBrand : C.inkSoft,
              fontFamily: BODY,
            }}
          >
            Hate Speech • In Progress
          </button>
        </div>
      </div>

      <div className={`fl-pipeline-journey ${isFact ? "" : "fl-pipeline-hate"}`} style={{ "--pipeline-count": total, "--lens-accent": currentAccent, "--lens-soft": currentAccentSoft }}>
        <div className="fl-pipeline-route" aria-hidden="true">
          <svg viewBox="0 0 240 700" preserveAspectRatio="none">
            <defs>
              <linearGradient id="flPipelineRouteGradient" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={C.supported} />
                <stop offset={`${100 / total}%`} stopColor={C.supported} />
                <stop offset={`${100 / total}%`} stopColor={isFact ? C.supported : C.warn} />
                <stop offset="100%" stopColor={isFact ? C.supported : C.warn} />
              </linearGradient>
            </defs>
            <path className="fl-pipeline-route-base" d={routePath} />
            <path className="fl-pipeline-route-progress" d={routePath} pathLength="1000" stroke="url(#flPipelineRouteGradient)" style={{ strokeDashoffset: 1000 * (1 - scrollProgress) }} />
            {routePoints.map((point, index) => (
              <circle key={index} className={`fl-pipeline-route-node ${index === 0 ? "is-data-prep" : "is-later-step"} ${index <= activeStepIndex ? "is-passed" : ""} ${index === activeStepIndex ? "is-current" : ""}`} style={{ "--stage-accent": !isFact && index > 0 ? C.warn : C.supported }} cx={point.x} cy={point.y} r="5" />
            ))}
          </svg>
          <div className="fl-pipeline-moving-lens" style={{ left: `${(lensPoint.x / 240) * 100}%`, top: `${(lensPoint.y / 700) * 100}%` }}>
            <div className="fl-pipeline-moving-glass">
              <span>{String(activeStepIndex + 1).padStart(2, "0")} / {String(total).padStart(2, "0")}</span>
              <b>{lensStepTitle}</b>
            </div>
            <span className="fl-pipeline-moving-handle" />
          </div>
        </div>

        <div className="fl-pipeline-stage-list">
        {steps.map((item, i) => {
          const title = item[0];
          const body = item[1];
          const done = !isFact && item[2];
          return <div key={title} className={`fl-pipeline-stage ${!isFact && i === 0 ? "is-data-prep" : ""} ${i === activeStepIndex ? "is-current" : i < activeStepIndex ? "is-passed" : ""}`}>
            <span className="fl-pipeline-stage-number" style={{ color: isFact ? C.brandInk : i === 0 ? C.supported : C.warn }}>{String(i + 1).padStart(2, "0")}</span>
            <div className="fl-pipeline-stage-copy">
              <div><h3>{title}</h3><span style={{ color: isFact || i === 0 ? C.supported : C.warn }}>{isFact ? "ACTIVE" : done ? "DONE" : "PLANNED"}</span></div>
              <p>{body}</p>
            </div>
          </div>;
        })}
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------
// MASCOT, INTERACTIVE MINI-APP PREVIEW & WATERMARK FOOTER (Images 1, 2, 3, 6, 7)
// ---------------------------------------------------------------------------

function LensMascot({ mood = "neutral", colorA = "#84A98C", colorB = "#52796F", size = 76, badge = null, bowtie = true, delay = "0s", trackGlobalPointer = false, circular = false, className = "" }) {
  const rawUid = useId();
  const uid = `flm-${rawUid.replace(/[^a-zA-Z0-9]/g, "")}`;
  const mascotRef = useRef(null);
  const [gaze, setGaze] = useState({ x: 0, y: 0 });
  const [pointerFace, setPointerFace] = useState(null);
  const faceCycle = useRef("");
  const trackPointer = (event) => {
    const rect = mascotRef.current?.getBoundingClientRect();
    if (!rect) return;
    const x = Math.max(-2.4, Math.min(2.4, ((event.clientX - rect.left) / rect.width - 0.5) * 5));
    const y = Math.max(-2.4, Math.min(2.4, ((event.clientY - rect.top) / rect.height - 0.5) * 5));
    setGaze({ x, y });
    const nextFace = x > 0.9 ? "happy" : x < -0.9 ? "unsure" : y < -0.7 ? "thinking" : "neutral";
    if (nextFace !== faceCycle.current) { faceCycle.current = nextFace; setPointerFace(nextFace); }
  };
  const activeMood = pointerFace || mood;
  useEffect(() => {
    if (!trackGlobalPointer) return undefined;
    const onMove = (event) => trackPointer(event);
    const onLeave = () => { setGaze({ x: 0, y: 0 }); setPointerFace(null); faceCycle.current = ""; };
    window.addEventListener("pointermove", onMove, { passive: true });
    window.addEventListener("blur", onLeave);
    return () => { window.removeEventListener("pointermove", onMove); window.removeEventListener("blur", onLeave); };
  }, [trackGlobalPointer]);
  return (
    <div ref={mascotRef} onPointerMove={trackPointer} onPointerLeave={() => { setGaze({ x: 0, y: 0 }); setPointerFace(null); faceCycle.current = ""; }} className={`relative inline-flex flex-col items-center fl-bob select-none ${className}`} style={{ animationDelay: delay }}>
      {badge && (
        <span
          className="absolute -top-3 -right-2 text-xs font-extrabold px-1.5 py-0.5 rounded-full"
          style={{ color: C.ink, fontFamily: MONO }}
        >
          {badge}
        </span>
      )}
      <svg width={size} height={size} viewBox="0 0 100 100" fill="none" aria-hidden="true">
        <defs>
          <radialGradient id={`${uid}-g`} cx="35%" cy="30%" r="70%">
            <stop offset="0%" stopColor={`var(--fl-mascot-color-a, ${colorA})`} />
            <stop offset="100%" stopColor={`var(--fl-mascot-color-b, ${colorB})`} />
          </radialGradient>
          <filter id={`${uid}-n`}>
            <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" stitchTiles="stitch" result="noise" />
            <feColorMatrix type="matrix" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 0.14 0" in="noise" result="softNoise" />
            <feComposite in="softNoise" in2="SourceGraphic" operator="atop" />
          </filter>
        </defs>
        {/* soft organic blob */}
        {circular ? <circle cx="50" cy="50" r="40" fill={`url(#${uid}-g)`} filter={`url(#${uid}-n)`} /> : <path
          d="M50 10 C75 10, 90 26, 89 51 C88 76, 73 90, 49 89 C25 88, 11 74, 11 49 C11 25, 26 10, 50 10 Z"
          fill={`url(#${uid}-g)`}
          filter={`url(#${uid}-n)`}
        />}
        {/* eyes */}
        {activeMood === "happy" ? (
          <>
            <path d="M33 47 Q38 41 43 47" stroke="#0B0F0C" strokeWidth="3.2" strokeLinecap="round" fill="none" />
            <path d="M57 47 Q62 41 67 47" stroke="#0B0F0C" strokeWidth="3.2" strokeLinecap="round" fill="none" />
          </>
        ) : activeMood === "sleeping" ? (
          <>
            <path d="M33 48 Q38 51 43 48" stroke="#0B0F0C" strokeWidth="2.8" strokeLinecap="round" fill="none" />
            <path d="M57 48 Q62 51 67 48" stroke="#0B0F0C" strokeWidth="2.8" strokeLinecap="round" fill="none" />
          </>
        ) : activeMood === "alert" ? (
          <>
            <path d="M32 39 L44 43" stroke="#0B0F0C" strokeWidth="3" strokeLinecap="round" />
            <path d="M68 39 L56 43" stroke="#0B0F0C" strokeWidth="3" strokeLinecap="round" />
            <g style={{ transform: `translate(${gaze.x}px, ${gaze.y}px)`, transition: "transform 90ms ease-out" }}><ellipse cx="39" cy="48" rx="3.4" ry="4.6" fill="#0B0F0C" /><ellipse cx="61" cy="48" rx="3.4" ry="4.6" fill="#0B0F0C" /></g>
            <line x1="45" y1="62" x2="55" y2="62" stroke="#0B0F0C" strokeWidth="2.6" strokeLinecap="round" />
          </>
        ) : activeMood === "unsure" ? (
          <>
            <path d="M33 41 L43 39" stroke="#0B0F0C" strokeWidth="2.5" strokeLinecap="round" />
            <path d="M57 39 L67 41" stroke="#0B0F0C" strokeWidth="2.5" strokeLinecap="round" />
            <g style={{ transform: `translate(${gaze.x}px, ${gaze.y}px)`, transition: "transform 90ms ease-out" }}><ellipse cx="39" cy="49" rx="3.3" ry="4.5" fill="#0B0F0C" /><ellipse cx="61" cy="49" rx="3.3" ry="4.5" fill="#0B0F0C" /></g>
            <line x1="46" y1="63" x2="54" y2="62" stroke="#0B0F0C" strokeWidth="2.4" strokeLinecap="round" />
          </>
        ) : (
          /* straight / neutral / thinking face */
          <>
            <g style={{ transform: `translate(${gaze.x}px, ${gaze.y}px)`, transition: "transform 90ms ease-out" }}>
              <ellipse cx="39" cy="47" rx="3.5" ry="5.2" fill="#0B0F0C" />
              <ellipse cx="61" cy="47" rx="3.5" ry="5.2" fill="#0B0F0C" />
              <circle cx="40.3" cy="45.2" r="1.2" fill="#FFFFFF" />
              <circle cx="62.3" cy="45.2" r="1.2" fill="#FFFFFF" />
            </g>
            {activeMood === "thinking" && <path d="M56 38 L66 36" stroke="#0B0F0C" strokeWidth="2.6" strokeLinecap="round" />}
          </>
        )}
        {/* expressive mouth */}
        {activeMood === "happy" && <path d="M42 62 Q50 70 58 62" stroke="#101512" strokeWidth="3" strokeLinecap="round" fill="none" />}
        {activeMood !== "happy" && bowtie && (
          <g transform="translate(50, 74)">
            <polygon points="-9,-4 0,0 -9,4" fill="#101512" />
            <polygon points="9,-4 0,0 9,4" fill="#101512" />
            <circle cx="0" cy="0" r="2.2" fill="#1E2922" />
          </g>
        )}
      </svg>
      <div className="w-10 h-2 rounded-full blur-[3px] -mt-1 opacity-55" style={{ backgroundColor: "#000" }} />
    </div>
  );
}

const MASCOT_STATES = [
  { mood: "neutral", label: "Reading claim", colorA: "#95B89D", colorB: "#588157", badge: null, bowtie: true },
  { mood: "thinking", label: "Resolving pronouns", colorA: "#A3B18A", colorB: "#4F6D45", badge: "•••", bowtie: false },
  { mood: "unsure", label: "Checking Urdu & EN", colorA: "#E9C46A", colorB: "#A47E2C", badge: "?", bowtie: false },
  { mood: "happy", label: "Verified & cited", colorA: "#74C69D", colorB: "#40916C", badge: "✓", bowtie: true },
  { mood: "sleeping", label: "Opinion skipped", colorA: "#74C0FC", colorB: "#3B6E8C", badge: "zz", bowtie: false },
  { mood: "alert", label: "Flagging hate cue", colorA: "#FF8FA3", colorB: "#C9184A", badge: "!", bowtie: false },
];

function MascotMoodStrip() {
  const [activeState, setActiveState] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => setActiveState((current) => (current + 1) % MASCOT_STATES.length), 1700);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <section className="fl-signal-console mt-20 py-8 px-5 sm:px-8 rounded-3xl" style={{ border: `1px solid ${C.line}`, background: `linear-gradient(145deg, ${C.paperRaised}, ${C.paperSoft})` }}>
      <div className="flex flex-wrap items-end justify-between gap-4 mb-7">
        <div>
          <p className="text-xs font-bold uppercase tracking-widest mb-1.5" style={{ color: C.brandInk, fontFamily: MONO }}>SIGNAL FLOW · LIVE SAMPLE</p>
          <h3 className="text-xl sm:text-2xl font-bold" style={{ color: C.ink, fontFamily: DISPLAY }}>Watch a claim change state.</h3>
          <p className="mt-1 text-xs" style={{ color: C.inkFaint }}>Select a stage to inspect its role in the review.</p>
        </div>
        <div className="fl-signal-readout">
          <span>ACTIVE STATE</span><b>{String(activeState + 1).padStart(2, "0")} <i>/</i> {String(MASCOT_STATES.length).padStart(2, "0")}</b>
        </div>
      </div>
      <div className="fl-signal-track" style={{ "--signal-progress": `${(activeState / (MASCOT_STATES.length - 1)) * 100}%` }}>
        <div className="fl-signal-line" aria-hidden="true"><span /></div>
        {MASCOT_STATES.map((m, i) => (
          <button key={m.label} type="button" className={`fl-signal-state ${i === activeState ? "is-active" : i < activeState ? "is-passed" : ""}`} onClick={() => setActiveState(i)} aria-pressed={i === activeState}>
            <LensMascot
              mood={m.mood}
              colorA={m.colorA}
              colorB={m.colorB}
              size={68}
              badge={m.badge}
              bowtie={m.bowtie}
              delay={`${i * 0.28}s`}
            />
            <span className="fl-signal-state-label" style={{ fontFamily: BODY }}>
              {m.label}
            </span>
            <span className="fl-signal-state-index">STAGE {String(i + 1).padStart(2, "0")}</span>
          </button>
        ))}
      </div>
    </section>
  );
}

const SHOWCASE_CASES = [
  {
    id: "eiffel",
    pill: "Historic fact",
    prompt: "The Eiffel Tower was completed in 1889.",
    reply: "Supported (96% confidence). Matched against FEVER benchmark passages confirming completion in 1889.",
    hate: "Normal. No targeted group or dehumanizing cues detected.",
    evidence: "FEVER 2018 · BM25 24.8 · BGE cosine 0.91",
  },
  {
    id: "coref",
    pill: "Pronoun coref",
    prompt: "The COVID 19 vaccine received official authorization. It was evaluated in randomized clinical trials.",
    reply: "Supported (89%). LingMessCoref resolved 'It' to 'The COVID 19 vaccine' before retrieving SciFact trials.",
    hate: "Normal. Neutral medical & regulatory statement.",
    evidence: "SciFact · 1 coref link resolved · DeBERTa v3 NLI",
  },
  {
    id: "urdu",
    pill: "Urdu claim",
    prompt: "پاکستان 1947 میں آزاد ہوا تھا۔",
    reply: "تصدیق شدہ (Supported · 92%). Urdu script detected automatically and checked with the UrduFactCheck and English corpus.",
    hate: "Normal. کوئی توہین آمیز مواد نہیں پایا گیا۔",
    evidence: "Urdu Corpus + FEVER · Bilingual response active",
  },
  {
    id: "hate",
    pill: "Hate cue",
    prompt: "They're all criminals who should be sent back.",
    reply: "Refuted / Unsubstantiated generalization. Flagged for dual lens review.",
    hate: "Hate (Module in Progress). Cues: ['all criminals', 'sent back'] · Target: National origin group.",
    evidence: "HateXplain schema + HateCheck diagnostic pattern",
  },
];

function InteractiveShowcase({ onLoadExample }) {
  const [activeId, setActiveId] = useState("eiffel");
  const [mode, setMode] = useState("fact");
  const [typedChars, setTypedChars] = useState(0);
  const [pipelineStep, setPipelineStep] = useState(-1);
  const [showVerdict, setShowVerdict] = useState(false);
  const [demoCycle, setDemoCycle] = useState(0);
  const active = SHOWCASE_CASES.find((c) => c.id === activeId) || SHOWCASE_CASES[0];
  const demoSteps = mode === "hate"
    ? ["Scanning language", "Reviewing context", "Assessing target"]
    : mode === "evidence"
      ? ["Searching the corpus", "Ranking passages", "Comparing sources"]
      : ["Extracting claims", "Retrieving evidence", "Comparing sources"];

  const resetDemo = () => { setTypedChars(0); setPipelineStep(-1); setShowVerdict(false); };

  useEffect(() => {
    let character = 0;
    let interval;
    const timers = [];

    interval = window.setInterval(() => {
      character = Math.min(active.prompt.length, character + 2);
      setTypedChars(character);
      if (character >= active.prompt.length) {
        window.clearInterval(interval);
        timers.push(window.setTimeout(() => setPipelineStep(0), 350));
        timers.push(window.setTimeout(() => setPipelineStep(1), 1150));
        timers.push(window.setTimeout(() => setPipelineStep(2), 1950));
        timers.push(window.setTimeout(() => setShowVerdict(true), 2750));
        timers.push(window.setTimeout(() => {
          setTypedChars(0);
          setPipelineStep(-1);
          setShowVerdict(false);
          setActiveId((currentId) => {
            const currentIndex = SHOWCASE_CASES.findIndex((item) => item.id === currentId);
            return SHOWCASE_CASES[(currentIndex + 1) % SHOWCASE_CASES.length].id;
          });
          setDemoCycle((cycle) => cycle + 1);
        }, 7600));
      }
    }, 28);

    return () => {
      window.clearInterval(interval);
      timers.forEach(window.clearTimeout);
    };
  }, [active.prompt, demoCycle]);

  const answer = mode === "fact" ? active.reply : mode === "hate" ? active.hate : active.evidence;

  return (
    <section className="mt-20">
      <div className="text-center mb-6">
        <p className="text-xs font-bold uppercase tracking-widest mb-1.5" style={{ color: C.brandInk, fontFamily: MONO }}>
          Interactive Case File Preview
        </p>
        <h3 className="text-2xl font-extrabold tracking-tight" style={{ color: C.ink, fontFamily: DISPLAY }}>
          See how FactLens answers before you run
        </h3>
      </div>

      <div
        className="fl-showcase-shell rounded-3xl overflow-hidden grid md:grid-cols-[250px_1fr]"
        style={{ backgroundColor: C.paperRaised, border: `1px solid ${C.lineStrong}`, boxShadow: C.shadowLg }}
      >
        <aside className="fl-showcase-sidebar p-5 flex flex-col justify-between border-b md:border-b-0 md:border-r" style={{ borderColor: C.line, backgroundColor: C.paperSoft }}>
          <div>
            <div className="flex items-center justify-between gap-2 mb-7 px-1">
              <div className="flex items-center gap-2">
                <LogoMark size={28} />
                <span className="text-sm font-bold" style={{ color: C.ink, fontFamily: DISPLAY }}>FactLens</span>
              </div>
              <span className="fl-demo-live"><i /> LIVE DEMO</span>
            </div>
            <p className="text-[10px] font-bold uppercase tracking-wider px-2 mb-2" style={{ color: C.inkFaint, fontFamily: MONO }}>
              Case library
            </p>
            <div className="flex flex-col gap-1">
              {SHOWCASE_CASES.map((c) => {
                const isSel = c.id === activeId;
                return (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => { resetDemo(); setActiveId(c.id); }}
                    className="text-left px-2.5 py-2 rounded-lg text-xs truncate transition-colors"
                    style={{
                      backgroundColor: isSel ? C.paperSoft : "transparent",
                      color: isSel ? C.ink : C.inkFaint,
                      border: isSel ? `1px solid ${C.lineStrong}` : "1px solid transparent",
                      fontFamily: BODY,
                    }}
                  >
                    {c.prompt}
                  </button>
                );
              })}
            </div>
          </div>

          <button
            type="button"
            onClick={() => onLoadExample?.(active.prompt)}
            className="mt-5 w-full py-2 px-3 rounded-lg text-xs font-bold inline-flex items-center justify-center gap-1.5 transition-transform hover:-translate-y-0.5"
            style={{ backgroundColor: C.brandSoft, color: C.brandInk, border: `1px solid ${tint(C.brand, 35)}`, fontFamily: BODY }}
          >
            Load in analyzer
            <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </aside>

        <div className="p-5 sm:p-7 flex flex-col justify-between min-h-[370px]">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
            <div>
              <p className="text-[10px] font-bold uppercase tracking-[0.16em]" style={{ color: C.inkFaint, fontFamily: MONO }}>CASE FILE <span className="fl-case-id">FL 2025 0418</span></p>
              <p className="mt-1 text-sm font-bold" style={{ color: C.ink, fontFamily: DISPLAY }}>Claim review workspace</p>
            </div>
            <div className="inline-flex p-1 rounded-xl" style={{ backgroundColor: C.paperSoft, border: `1px solid ${C.line}` }}>
              {[
                ["fact", "Fact Check"],
                ["hate", "Hate Speech"],
                ["evidence", "Evidence"],
              ].map(([k, label]) => (
                <button
                  key={k}
                  type="button"
                  onClick={() => setMode(k)}
                  className={`fl-demo-tab px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${mode === k ? "is-active" : ""}`}
                  style={{
                    backgroundColor: mode === k ? C.paperRaised : "transparent",
                    color: mode === k ? C.ink : C.inkFaint,
                    border: mode === k ? `1px solid ${C.lineStrong}` : "1px solid transparent",
                    fontFamily: BODY,
                  }}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="fl-demo-conversation flex flex-col gap-4 my-auto">
            <div className="flex justify-end">
              <div
                key={`${activeId}-q`}
                dir="auto"
                className="fl-demo-claim max-w-[82%] px-4 py-3 rounded-2xl rounded-br-sm text-sm font-medium"
                style={{ backgroundColor: C.brandSoft, color: C.brandInk, fontFamily: BODY }}
                aria-label="Animated sample claim"
              >
                {active.prompt.slice(0, typedChars)}{typedChars < active.prompt.length && <span className="fl-case-caret" aria-hidden="true" />}
              </div>
            </div>

            <div className="fl-demo-result max-w-[88%] px-4 py-3 rounded-2xl rounded-bl-sm" aria-live="polite">
              <div className="flex flex-col gap-2.5">
                {demoSteps.map((step, index) => {
                  const complete = showVerdict || pipelineStep > index;
                  const current = !showVerdict && pipelineStep === index;
                  return (
                    <div key={step} className={`fl-demo-step ${complete ? "is-complete" : ""} ${current ? "is-current" : ""}`}>
                      <span className="fl-demo-step-icon">{complete ? <CheckCircle2 /> : current ? <Loader2 className="fl-demo-spin" /> : <span />}</span>
                      <span>{step}</span>
                      {complete && <small>DONE</small>}
                    </div>
                  );
                })}
                {showVerdict ? (
                  <div key={`${activeId}-${mode}-${demoCycle}`} className="fl-demo-verdict">
                    <span className="fl-demo-verdict-label">{mode === "hate" ? "CONTEXT RESULT" : mode === "evidence" ? "SOURCE MATCH" : "VERDICT"}</span>
                    <p dir="auto">{answer}</p>
                  </div>
                ) : (
                  <p className="fl-demo-waiting">{pipelineStep < 0 ? "Listening for a claim" : "Following the evidence trail"}<span className="fl-demo-ellipsis">...</span></p>
                )}
              </div>
            </div>
          </div>

          <div className="mt-6 pt-4 flex flex-wrap items-center justify-center gap-2" style={{ borderTop: `1px solid ${C.line}` }}>
            {SHOWCASE_CASES.map((c) => (
              <button
                key={c.id}
                type="button"
                onClick={() => setActiveId(c.id)}
                className="px-3 py-1 rounded-full text-xs font-semibold transition-all"
                style={{
                  backgroundColor: c.id === activeId ? C.brandSoft : "transparent",
                  color: c.id === activeId ? C.brandInk : C.inkFaint,
                  border: `1px solid ${c.id === activeId ? C.brand : C.lineStrong}`,
                  fontFamily: BODY,
                }}
              >
                {c.pill}
              </button>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}

function DeveloperFooter() {
  const [copied, setCopied] = useState(false);
  const copyRepo = () => {
    navigator.clipboard?.writeText("https://github.com/syedairhakazmi/FactLens");
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <footer className="w-full relative z-10 mt-10">
      {/* Image 6 style Developer / Contact Card */}
      <div className="w-full px-5 sm:px-8 xl:px-12 2xl:px-16 mb-16">
        <div
          className="p-6 sm:p-8 rounded-3xl flex flex-col sm:flex-row items-center justify-between gap-6"
          style={{
            background: "linear-gradient(135deg, color-mix(in srgb, var(--fl-brand) 14%, var(--fl-paper-raised)), var(--fl-paper-soft))",
            border: `1px solid ${C.lineStrong}`,
          }}
        >
          <div className="flex items-center gap-5">
            <LensMascot mood="neutral" size={72} className="fl-built-story-mascot" />
            <div>
              <h3 className="text-2xl sm:text-3xl font-extrabold tracking-tight" style={{ color: C.ink, fontFamily: DISPLAY }}>
                Built for truth & safety.
              </h3>
              <p className="text-sm mt-1 max-w-md" style={{ color: C.inkSoft, fontFamily: BODY }}>
                Final Year Project at <strong style={{ color: C.brandInk }}>FAST NUCES Islamabad</strong>. Built by <strong style={{ color: C.ink }}>Irha Kazmi, Areesha Hussain, and Shaheera Kashif</strong>.
              </p>
            </div>
          </div>

          <div className="flex flex-col items-stretch sm:items-end gap-2 shrink-0 w-full sm:w-auto">
            <a
              href="https://github.com/syedairhakazmi/FactLens"
              target="_blank"
              rel="noreferrer"
              className="fl-shine-btn inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full text-xs font-bold"
              style={{ backgroundColor: C.brand, color: C.onBrand, fontFamily: BODY }}
            >
              <ArrowUpRight className="w-4 h-4" />
              View on GitHub
            </a>
            <button
              type="button"
              onClick={copyRepo}
              className="inline-flex items-center justify-between gap-3 px-3.5 py-1.5 rounded-lg text-[11px]"
              style={{ backgroundColor: C.paperSoft, color: C.inkFaint, border: `1px solid ${C.lineStrong}`, fontFamily: MONO }}
            >
              <span>github.com/syedairhakazmi/FactLens</span>
              <span style={{ color: C.brandInk }}>{copied ? "copied" : "copy"}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Image 7 style Giant Watermark + Developer Name Bar */}
      <div className="relative overflow-hidden pt-10 pb-8 border-t" style={{ borderColor: C.line }}>
        <div className="w-full px-5 sm:px-8 xl:px-12 2xl:px-16 relative flex flex-col items-center">
          <div className="fl-footer-lockup">
            <div className="fl-footer-mascot relative z-10 -mb-6 sm:-mb-10">
              <LensMascot mood="neutral" size={82} trackGlobalPointer />
            </div>
            <div
              className="fl-footer-watermark select-none text-center font-extrabold tracking-tighter leading-none w-full"
              style={{
                fontFamily: DISPLAY,
                fontSize: "clamp(4.2rem, 16vw, 12rem)",
              }}
              aria-label="FactLens"
            >
              {"factlens".split("").map((letter, index) => <span className="fl-footer-letter" key={`${letter}-${index}`} aria-hidden="true" style={{ "--letter-index": index }}>{letter}</span>)}
            </div>
          </div>
          <div className="fl-footer-meta w-full flex flex-col sm:flex-row items-center justify-between gap-2 pt-4 text-sm" style={{ color: C.inkSoft, fontFamily: BODY }}>
            <span>FactLens · Bilingual Fact Verification &amp; Hate Speech Detection</span>
            <span style={{ fontFamily: BODY, color: C.ink, fontWeight: 650 }}>Irha Kazmi · Areesha Hussain · Shaheera Kashif</span>
          </div>
        </div>
      </div>
    </footer>
  );
}

// ---------------------------------------------------------------------------
// SCREEN 2 - LOADING
// ---------------------------------------------------------------------------

const STAGES = [
  "Resolving pronoun references (LingMessCoref)",
  "Identifying factual claims (spaCy)",
  "Extracting claims & statements",
  "Retrieving evidence passages",
  "Dense semantic retrieval (BAAI bge base)",
  "Generating verification report",
];
const COREF_STAGE_INDEX = 0;
const SUFFICIENCY_STAGE_INDEX = 4;

const RETRY_SUBSTEPS = [
  { label: "Initial evidence search (local corpus)", icon: Database },
  { label: "Evidence insufficient", icon: AlertTriangle },
  { label: "One bounded retry triggered", icon: RefreshCw },
  { label: "Retrieved evidence again", icon: CheckCircle2 },
];
const WIKI_SUBSTEPS = [
  { label: "Initial evidence search (local corpus)", icon: Database },
  { label: "Evidence insufficient", icon: AlertTriangle },
  { label: "One bounded retry triggered", icon: RefreshCw },
  { label: "Local evidence remains insufficient", icon: AlertTriangle },
  { label: "Optional Wikipedia fallback (preview)", icon: Globe2 },
  { label: "Wikipedia evidence retrieved", icon: CheckCircle2 },
];

function LoadingScreen({ stageIndex, usedRetry, usedWikipediaFallback, corefCount, analyzedText }) {
  const [subStep, setSubStep] = useState(0);
  const substeps = usedWikipediaFallback ? WIKI_SUBSTEPS : RETRY_SUBSTEPS;

  useEffect(() => {
    if (stageIndex !== SUFFICIENCY_STAGE_INDEX || !usedRetry) return;
    const timers = substeps.slice(1).map((_, idx) => setTimeout(() => setSubStep(idx + 1), 220 * (idx + 1)));
    return () => timers.forEach(clearTimeout);
  }, [stageIndex, usedRetry, usedWikipediaFallback, substeps]);

  const progressPct = Math.min(100, (stageIndex / STAGES.length) * 100);

  return (
    <div className="fl-page-enter relative min-h-screen overflow-x-clip" style={{ backgroundColor: C.paper }}>
      <CursorPixelGrid />
      <div className="fl-backdrop" aria-hidden="true" />
      <div className="relative">
        <TopBar />
        <div className="fl-investigation-chapters" aria-label="Review progress">
          <span className="is-complete"><b>01</b> YOUR QUESTION</span><i className="is-complete" />
          <span className="is-current"><b>02</b> FOLLOW THE EVIDENCE</span><i />
          <span><b>03</b> CLEAR ANSWER</span>
        </div>
        <main className="mx-auto w-full px-5 sm:px-8 xl:px-12 pt-10 pb-20">
          <section className="fl-case-build fl-fade-up">
            <div className="fl-case-build-head">
              <div className="fl-case-build-mark"><div className="fl-pulse absolute inset-0 rounded-full" /><LogoMark size={48} /></div>
              <div className="min-w-0 flex-1">
                <p className="fl-case-kicker">CASE ASSEMBLY · LIVE TRACE</p>
                <h2 style={{ color: C.ink, fontFamily: DISPLAY, fontWeight: 750, fontSize: "clamp(1.65rem, 3vw, 2.5rem)", letterSpacing: "-0.035em" }}>Building your evidence file</h2>
                <p className="mt-1 text-sm" style={{ color: C.inkSoft }}>Each claim is traced through language, context, retrieval and verification.</p>
              </div>
              <div className="fl-case-counter"><span>ACTIVE STAGE</span><b>{String(Math.min(stageIndex + 1, STAGES.length)).padStart(2, "0")}</b><small>of {String(STAGES.length).padStart(2, "0")}</small></div>
            </div>
            <div className="fl-case-progress"><span style={{ width: `${progressPct}%` }} /></div>
            <div className="fl-case-layout">
              <aside className="fl-case-claim">
                <div className="fl-case-claim-label"><FileText className="w-4 h-4" /> SOURCE TEXT</div>
                <p dir="auto">{analyzedText || "Preparing the submitted text for analysis…"}</p>
                <div className="fl-case-signal"><span className="fl-case-signal-dot" /> Evidence signals are being mapped</div>
              </aside>
              <div className="fl-card fl-case-stage-list">
            {STAGES.map((s, i) => (
              <div key={s} className="flex flex-col gap-1.5">
                <div className="flex items-center gap-3">
                  {i < stageIndex ? (
                    <CheckCircle2 className="w-4 h-4 shrink-0 fl-pop-in" style={{ color: C.supported }} />
                  ) : i === stageIndex ? (
                    <Loader2 className="w-4 h-4 animate-spin shrink-0" style={{ color: C.brand }} />
                  ) : (
                    <div className="w-4 h-4 rounded-full shrink-0" style={{ border: `1.5px solid ${C.lineStrong}` }} />
                  )}
                  <span className="text-sm" style={{ color: i <= stageIndex ? C.ink : C.inkFaint, fontWeight: i === stageIndex ? 600 : 400 }}>{s}</span>
                </div>
                {i === stageIndex && <div className="ml-7 h-1 w-36 rounded-full overflow-hidden fl-shimmer-bar" style={{ backgroundColor: C.brandSoft }} />}

                {i === COREF_STAGE_INDEX && corefCount > 0 && stageIndex >= COREF_STAGE_INDEX && (
                  <div className="ml-7 flex items-center gap-2 fl-fade-up" style={{ borderLeft: `1px solid ${C.line}`, paddingLeft: "0.75rem" }}>
                    <Link2 className="w-3 h-3 shrink-0" style={{ color: C.info }} />
                    <span className="text-xs" style={{ color: C.info }}>Found {corefCount} reference{corefCount > 1 ? "s" : ""} to resolve</span>
                  </div>
                )}

                {i === SUFFICIENCY_STAGE_INDEX && usedRetry && stageIndex >= SUFFICIENCY_STAGE_INDEX && (
                  <div className="ml-7 flex flex-col gap-1.5 py-1" style={{ borderLeft: `1px solid ${C.line}`, paddingLeft: "0.75rem" }}>
                    {substeps.slice(0, subStep + 1).map((step, si) => {
                      const Icon = step.icon;
                      const isCurrent = si === subStep && stageIndex === SUFFICIENCY_STAGE_INDEX;
                      return (
                        <div key={step.label} className="flex items-center gap-2 fl-fade-up">
                          <Icon className={`w-3 h-3 shrink-0 ${isCurrent ? "fl-scan" : ""}`} style={{ color: isCurrent ? C.brand : C.inkFaint }} />
                          <span className="text-xs" style={{ color: isCurrent ? C.brand : C.inkFaint, fontWeight: isCurrent ? 600 : 400 }}>{step.label}</span>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
              </div>
            </div>
            <div className="fl-case-footer"><span><span className="fl-case-live-dot" /> ANALYSIS IN PROGRESS</span><span>Stage transitions update as evidence is gathered</span></div>
          </section>
        </main>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// SCREEN 2b - LIVE TRACE
// What the server is doing right now, streamed from /api/analyze/stream: the claims it
// split the text into, and for each claim the evidence sources it tries one after the other
// (English corpus -> translated Urdu corpus -> Wikipedia; Urdu input starts with the Urdu corpus).
// ---------------------------------------------------------------------------

const emptyTrace = () => ({ language: null, stages: {}, corefCount: 0, method: null, translated: null, sentences: [], claims: [], finished: false });

// urdu script reads right to left; roman urdu and english read left to right
const hasUrduScript = (text) => /[\u0600-\u06FF]/.test(text || "");
const textDir = (text) => (hasUrduScript(text) ? "rtl" : "ltr");

// pure reducer for one streamed event
function applyTraceEvent(trace, ev) {
  const updateClaim = (id, change) => ({
    ...trace,
    claims: trace.claims.map((c) => (c.id === id ? change(c) : c)),
  });
  switch (ev.event) {
    case "language":
      return { ...trace, language: ev.language };
    case "stage":
      return {
        ...trace,
        stages: { ...trace.stages, [ev.stage]: ev.state },
        corefCount: ev.stage === "coref" && ev.state === "done" ? ev.count || 0 : trace.corefCount,
        method: ev.method || trace.method,
        translated: ev.stage === "translate" && ev.state === "done" ? ev.detail : trace.translated,
      };
    case "sentences":
      return { ...trace, sentences: ev.items || [] };
    case "claim":
      return { ...trace, claims: [...trace.claims, { id: ev.id, text: ev.text, source: ev.source, convertedFrom: ev.converted_from || null, chunkOf: ev.chunk_of || null, chain: ev.chain || null, native: !!ev.native, kind: ev.kind, category: ev.category, steps: {}, order: [], done: null }] };
    case "step":
      return updateClaim(ev.id, (c) => ({
        ...c,
        steps: { ...c.steps, [ev.source]: { state: ev.state, verdict: ev.verdict, detail: ev.detail } },
        order: c.order.includes(ev.source) ? c.order : [...c.order, ev.source],
      }));
    case "claim_done":
      return updateClaim(ev.id, (c) => ({ ...c, done: { verdict: ev.verdict, confidence: ev.confidence, source: ev.source } }));
    default:
      return trace;
  }
}

const SOURCE_META = {
  urdu_corpus: { label: "Urdu corpus, searched in Urdu", hint: "your Urdu sentence", icon: Database },
  english_corpus: { label: "English evidence corpus", hint: "local passages", icon: Database },
  translated_corpus: { label: "Urdu corpus, searched with the English text", hint: "offline translations", icon: Languages },
  retry: { label: "Retry: every corpus again, deeper", hint: "stronger next passages", icon: RefreshCw },
  wikipedia: { label: "Wikipedia", hint: "last resort", icon: Globe2 },
  other_readings: { label: "Other readings of the Urdu text", hint: "alternative translations", icon: RefreshCw },
  online: { label: "Online retrieval (GDELT + Google Fact Check Tools)", hint: "enhanced only", icon: Globe2 },
  translate_to_english: { label: "Translate the Urdu claim to English", hint: "for the English sources", icon: Languages },
  translate_to_urdu: { label: "Translate the claim to Urdu", hint: "for the Urdu corpus", icon: Languages },
};

// 38.2s under a minute, 2m 05s above it
function formatDuration(seconds) {
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const total = Math.floor(seconds);
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  const rest = String(total % 60).padStart(2, "0");
  return hours > 0 ? `${hours}h ${String(minutes).padStart(2, "0")}m ${rest}s` : `${minutes}m ${rest}s`;
}

function sourceChain(trace, claim) {
  // the order the backend tries them in: Urdu text starts in the Urdu corpus, English text in the English corpus; when nothing
  // decides, every corpus is retried, and Wikipedia is the last resort
  // the backend sends the exact list for each claim:
  //   Urdu claim:    Urdu corpus -> Urdu corpus via English translations -> translate to English -> English corpus -> retry -> Wikipedia
  //   English claim: English corpus -> Urdu corpus via English translations -> translate to Urdu -> Urdu corpus -> retry -> Wikipedia
  const base = claim.chain || (claim.native
    ? ["urdu_corpus", "translated_corpus", "translate_to_english", "english_corpus", "retry", "wikipedia"]
    : ["english_corpus", "translated_corpus", "translate_to_urdu", "urdu_corpus", "retry", "wikipedia"]);
  // another reading of the Urdu text is only tried after wikipedia; the online services are the last step of enhanced mode
  return [...base, ...(claim.order.includes("other_readings") ? ["other_readings"] : []), ...(claim.steps.online ? ["online"] : [])];
}

function traceRowState(claim, source) {
  const step = claim.steps[source];
  if (step) return step.state; // checking | hit | miss
  return claim.done ? "skipped" : "pending";
}

function TraceSourceRow({ source, state, verdict, detail }) {
  const meta = SOURCE_META[source];
  const Icon = meta.icon;
  const color = state === "done" ? C.supported : state === "hit" ? (VERDICT_TEXT_COLOR[verdict] || C.supported) : state === "checking" ? C.brand : state === "miss" ? C.inkSoft : C.inkFaint;
  const dim = state === "pending" || state === "skipped";
  const statusIcon = state === "checking"
    ? <Loader2 className="w-3.5 h-3.5 animate-spin" style={{ color: C.brand }} />
    : state === "hit" || state === "done"
      ? <CheckCircle2 className="w-3.5 h-3.5 fl-pop-in" style={{ color }} />
      : state === "miss"
        ? <XCircle className="w-3.5 h-3.5 fl-pop-in" style={{ color: C.inkFaint }} />
        : state === "skipped"
          ? <MinusCircle className="w-3.5 h-3.5" style={{ color: C.lineStrong }} />
          : <Circle className="w-3.5 h-3.5" style={{ color: C.lineStrong }} />;
  const isTranslate = source === "translate_to_english" || source === "translate_to_urdu";
  const isOnline = source === "online";
  const note = state === "checking" ? (isTranslate ? "translating…" : "searching…")
    : state === "done" ? "done"
    : state === "hit" ? (isOnline ? "online sources found" : `decided: ${verdict}`)
    : state === "miss" ? (isOnline ? "no online context" : "no decisive match")
    : state === "skipped" ? "not needed"
    : "queued";
  return (
    <div className="flex items-start gap-2.5" style={{ opacity: dim ? 0.55 : 1, transition: "opacity 0.25s ease" }}>
      <span className="mt-0.5 shrink-0">{statusIcon}</span>
      <Icon className="w-3.5 h-3.5 mt-0.5 shrink-0" style={{ color: state === "checking" ? C.brand : C.inkFaint }} />
      <div className="min-w-0 flex-1">
        <span className="text-xs" style={{ color: state === "checking" || state === "hit" ? C.ink : C.inkSoft, fontFamily: BODY, fontWeight: state === "checking" || state === "hit" ? 700 : 500, textDecoration: state === "skipped" ? "line-through" : "none" }}>{meta.label}</span>
        <span className="text-[11px] ml-2" style={{ color: state === "hit" || state === "done" ? color : C.inkFaint, fontFamily: MONO, animation: state === "checking" ? "flBlink 1.4s ease-in-out infinite" : "none" }}>{note}</span>
        {detail && <p className="text-xs mt-0.5 leading-snug" style={{ color: C.inkSoft, fontFamily: BODY }} dir={textDir(detail)}>{detail}</p>}
      </div>
    </div>
  );
}

function TraceClaimCard({ trace, claim, number }) {
  const skipped = claim.kind === "skipped";
  const chain = skipped ? [] : sourceChain(trace, claim);
  // claims are checked one after another: a claim that has not tried any source yet is waiting for the ones before it
  const waiting = !skipped && !claim.done && Object.keys(claim.steps).length === 0;
  const running = !skipped && !claim.done && !waiting;
  const railColor = skipped ? C.opinion : claim.done ? (VERDICT_TEXT_COLOR[claim.done.verdict] || C.inkFaint) : waiting ? C.lineStrong : C.brand;
  return (
    <div className="fl-fade-up fl-card overflow-hidden flex">
      <div className="w-1.5 shrink-0" style={{ backgroundColor: railColor, transition: "background-color 0.3s ease" }} />
      <div className="flex-1 min-w-0 p-4 flex flex-col gap-3">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-xs font-medium mb-1" style={{ color: C.inkFaint, fontFamily: MONO }}>Claim {number}</p>
            {claim.source ? (
              <>
                {/* an Urdu claim stays in the user's own Urdu words; the English line is only the reading used for the English sources */}
                <p className="text-sm leading-relaxed" style={{ color: C.ink, fontFamily: BODY, fontWeight: 600 }} dir={textDir(claim.source)}>{claim.source}</p>
                <p className="text-xs mt-1.5 leading-snug" style={{ color: C.inkSoft, fontFamily: BODY }}><span style={{ fontFamily: MONO, color: C.inkFaint }}>EN </span>{claim.text}</p>
              </>
            ) : (
              <>
                {/* English stays English; Roman Urdu (or any other language) is shown converted to English */}
                <p className="text-sm leading-snug" style={{ color: C.ink, fontFamily: BODY, fontWeight: 600 }} dir="ltr">{claim.text}</p>
                {claim.convertedFrom ? (
                  <p className="text-[11px] mt-1.5 leading-snug" style={{ color: C.inkFaint, fontFamily: BODY }}><span style={{ fontFamily: MONO }}>converted to English from: </span>{claim.convertedFrom}</p>
                ) : claim.chunkOf ? (
                  <p className="text-[11px] mt-1.5 leading-snug" style={{ color: C.inkFaint, fontFamily: BODY }}><span style={{ fontFamily: MONO }}>chunk from: </span>{claim.chunkOf}</p>
                ) : null}
              </>
            )}
          </div>
          <div className="shrink-0 pt-0.5">
            {skipped ? <OpinionPill label={claim.category === "Opinion" ? "Opinion, not checked" : "Not checked"} />
              : claim.done ? <span className="fl-pop-in inline-block"><VerdictPill verdict={claim.done.verdict} /></span>
              : waiting ? <span className="inline-flex items-center gap-1.5 text-xs" style={{ color: C.inkFaint, fontFamily: MONO }}><Circle className="w-3.5 h-3.5" />waiting</span>
              : <span className="inline-flex items-center gap-1.5 text-xs" style={{ color: C.brand, fontFamily: MONO }}><Loader2 className="w-3.5 h-3.5 animate-spin" />checking</span>}
          </div>
        </div>
        {!skipped && (
          <div className="flex flex-col gap-2 pt-3" style={{ borderTop: `1px solid ${C.line}` }}>
            {chain.map((source) => (
              <TraceSourceRow key={source} source={source} state={traceRowState(claim, source)} verdict={claim.steps[source]?.verdict} detail={claim.steps[source]?.detail} />
            ))}
          </div>
        )}
        {running && <div className="h-1 w-full rounded-full overflow-hidden fl-shimmer-bar" style={{ backgroundColor: C.brandSoft }} />}
      </div>
    </div>
  );
}

function TraceStageChip({ label, state, detail }) {
  const active = state === "start";
  const done = state === "done";
  return (
    <div className="flex items-center gap-2 rounded-full px-3 py-1.5" style={{ border: `1px ${done || active ? "solid" : "dashed"} ${done ? C.supported : active ? C.brand : C.lineStrong}`, backgroundColor: done ? C.supportedSoft : active ? C.brandSoft : "transparent", transition: "all 0.25s ease" }}>
      {active ? <Loader2 className="w-3.5 h-3.5 animate-spin" style={{ color: C.brand }} /> : done ? <CheckCircle2 className="w-3.5 h-3.5 fl-pop-in" style={{ color: C.supported }} /> : <Circle className="w-3.5 h-3.5" style={{ color: C.lineStrong }} />}
      <span className="text-xs" style={{ color: done || active ? C.ink : C.inkFaint, fontFamily: BODY, fontWeight: active ? 700 : 500 }}>{label}</span>
      {detail && <span className="text-[11px]" style={{ color: C.inkFaint, fontFamily: MONO }}>{detail}</span>}
    </div>
  );
}

function LiveTraceScreen({ trace, receivedAny, inputText }) {
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    const started = Date.now();
    const timer = setInterval(() => setElapsed((Date.now() - started) / 1000), 100);
    return () => clearInterval(timer);
  }, []);
  const endRef = useRef(null);
  useEffect(() => {
    // keep the newest claim in view while the list grows
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [trace.claims.length]);

  const isUrdu = trace.language === "ur";
  const factClaims = trace.claims.filter((c) => c.kind === "fact");
  const doneCount = factClaims.filter((c) => c.done).length;
  const verifyState = trace.finished || trace.stages.report ? "done" : factClaims.length > 0 ? "start" : undefined;
  const stageOf = (name) => (trace.finished ? "done" : trace.stages[name]);

  return (
    <div className="fl-page-enter relative min-h-screen overflow-x-clip" style={{ backgroundColor: C.paper }}>
      <div className="fl-backdrop" aria-hidden="true" />
      <div className="relative">
      <TopBar />
      <div className="fl-investigation-chapters" aria-label="Review progress">
        <span className="is-complete"><b>01</b> YOUR QUESTION</span><i className="is-complete" />
        <span className="is-current"><b>02</b> FOLLOW THE EVIDENCE</span><i />
        <span><b>03</b> CLEAR ANSWER</span>
      </div>
      <main className="mx-auto w-full max-w-3xl px-5 sm:px-8 py-10 flex flex-col gap-6">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="relative">
              <div className="fl-pulse absolute inset-0 rounded-xl" />
              <LogoMark size={44} />
            </div>
            <div>
              <p className="text-lg leading-tight" style={{ color: C.ink, fontFamily: DISPLAY, fontWeight: 700, letterSpacing: "-0.02em" }}>Following your question</p>
              <p className="text-xs" style={{ color: C.inkFaint, fontFamily: MONO, animation: trace.finished ? "none" : "flBlink 1.6s ease-in-out infinite" }}>
                {receivedAny ? (factClaims.length > 0 ? `${doneCount} of ${factClaims.length} claims checked` : "reading your text") : "waiting for the server"}
              </p>
            </div>
          </div>
          <span className="text-sm tabular-nums" style={{ color: C.inkFaint, fontFamily: MONO }}>{formatDuration(elapsed)}</span>
        </div>

        <div className="flex flex-wrap gap-2">
          {isUrdu && <TraceStageChip label="Translate Urdu" state={stageOf("translate")} />}
          <TraceStageChip label="Resolve references" state={stageOf("coref")} detail={trace.stages.coref === "done" && trace.corefCount > 0 ? `${trace.corefCount} found` : undefined} />
          <TraceStageChip label="Decompose claims" state={stageOf("claims")} detail={trace.stages.claims === "done" && factClaims.length > 0 ? `${factClaims.length} claim${factClaims.length > 1 ? "s" : ""}` : undefined} />
          <TraceStageChip label="Check evidence" state={trace.finished ? "done" : verifyState} />
          <TraceStageChip label="Write report" state={trace.finished ? "done" : trace.stages.report} />
        </div>

        <div className="fl-fade-up rounded-xl px-4 py-3 flex flex-col gap-2" style={{ border: `1px solid ${C.line}`, backgroundColor: C.paperSoft }}>
          <p className="text-xs" style={{ color: C.inkFaint, fontFamily: MONO }}>{isUrdu && trace.sentences.length > 0 ? "Your text, sentence by sentence" : "Your text"}</p>
          {isUrdu && trace.sentences.length > 0 ? (
            <div className="flex flex-col gap-2.5 max-h-56 overflow-y-auto fl-scrollbar pr-1">
              {trace.sentences.map((item, index) => (
                <div key={index} className="flex flex-col gap-0.5" style={{ borderLeft: `1px solid ${C.line}`, paddingLeft: "0.6rem" }}>
                  {/* the sentence exactly as typed; translations only appear on the claim cards */}
                  <p className="text-sm leading-relaxed" style={{ color: C.ink, fontFamily: BODY }} dir={textDir(item.original || item.english)}>{item.original || item.english}</p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm leading-relaxed max-h-40 overflow-y-auto fl-scrollbar whitespace-pre-line" style={{ color: C.ink, fontFamily: BODY }} dir={textDir(inputText)}>{inputText}</p>
          )}
        </div>

        <div className="flex flex-col gap-4">
          {trace.claims.map((claim, index) => (
            <TraceClaimCard key={claim.id} trace={trace} claim={claim} number={index + 1} />
          ))}
          {receivedAny && trace.claims.length === 0 && (
            <div className="flex items-center gap-2 text-xs" style={{ color: C.inkFaint, fontFamily: MONO }}>
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              splitting the text into checkable claims…
            </div>
          )}
          <div ref={endRef} />
        </div>
      </main>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// SCREEN 3 - RESULTS
// ---------------------------------------------------------------------------

function formatOnlineError(error) {
  const message = String(error ?? "");
  if (/GDELT.*(?:rate.limit|HTTP\s*429)/i.test(message)) {
    return "GDELT remained rate limited after FactLens automatically retried once (HTTP 429). No coverage links were returned. GDELT does not determine verdicts, and your local result remains available.";
  }
  return message;
}

function OnlineContext({ claim }) {
  const items = claim.onlineEvidence || [];
  const errors = claim.onlineErrors || [];
  const services = claim.onlineServices || [];
  if (!claim.onlineChecked) return null;
  const isUrdu = !!claim.textUr;
  return (
    <div className="mt-3 p-3 rounded-lg" style={{ backgroundColor: C.infoSoft, border: `1px solid ${tint(C.info, 26)}` }}>
      <div className="flex items-center gap-2 flex-wrap mb-1">
        <Globe2 className="w-3.5 h-3.5 shrink-0" style={{ color: C.info }} />
        <p className="text-xs font-semibold" style={{ color: C.info, fontFamily: MONO }}>
          {isUrdu ? "آن لائن معلومات (صرف اینہانسڈ موڈ)" : "Online retrieval (enhanced mode)"}
        </p>
        {services.length > 0 && (
          <span className="text-[10px] font-mono" style={{ color: C.inkFaint }}>{services.join(" + ")}</span>
        )}
        {claim.onlineElapsedMs != null && (
          <span className="text-[10px] font-mono ml-auto" style={{ color: C.inkFaint }}>{claim.onlineElapsedMs} ms</span>
        )}
      </div>
      <p className="text-xs italic mb-2" style={{ color: C.inkFaint, fontFamily: BODY }}>
        {isUrdu
          ? "GDELT کی سرخیاں مکمل مضمون نہیں ہوتیں۔ دو آزاد ناشروں کی مضبوط مطابقت ایک عارضی نتیجہ دے سکتی ہے؛ مکمل مضمون کھول کر دیکھیں۔ واضح شائع شدہ فیکٹ چیک ریٹنگ بھی فیصلہ بدل سکتی ہے۔"
          : "GDELT returns headlines, not full articles. Two independent, strongly aligned headlines can create a provisional result; open the links to review the full reporting. A clear published fact check rating can also change the verdict."}
      </p>
      {items.length === 0 ? (
        <p className="text-xs" style={{ color: C.inkSoft, fontFamily: BODY }}>
          {isUrdu ? "آن لائن خدمات نے اس دعوے کے لیے کچھ نہیں پایا۔" : "The online services returned nothing for this claim."}
        </p>
      ) : (
        <ul className="flex flex-col gap-2">
          {items.map((item, i) => (
            <li key={i} className="p-2 rounded-md" style={{ backgroundColor: C.paperRaised, border: `1px solid ${C.line}` }}>
              <div className="flex items-center gap-1.5 flex-wrap mb-0.5">
                <span className="text-[10px] font-bold uppercase tracking-wider px-1.5 py-0.5 rounded" style={{
                  fontFamily: MONO,
                  color: item.kind === "fact_check" ? C.opinion : C.info,
                  backgroundColor: item.kind === "fact_check" ? C.opinionSoft : C.infoSoft,
                }}>
                  {item.kind === "fact_check" ? "Fact check" : "Coverage"}
                </span>
                {item.rating && (
                  <span className="text-[10px] font-bold px-1.5 py-0.5 rounded" style={{ fontFamily: MONO, color: C.mixed, backgroundColor: C.mixedSoft }}>
                    {item.rating}
                  </span>
                )}
              </div>
              {item.url ? (
                <a href={item.url} target="_blank" rel="noreferrer noopener" className="text-sm font-semibold inline-flex items-start gap-1" style={{ color: C.ink, fontFamily: BODY, textDecoration: "underline", textUnderlineOffset: 2 }}>
                  <span dir="auto">{item.title}</span>
                  <ExternalLink className="w-3 h-3 shrink-0 mt-1" style={{ color: C.inkFaint }} />
                </a>
              ) : (
                <span className="text-sm font-semibold" style={{ color: C.ink, fontFamily: BODY }} dir="auto">{item.title}</span>
              )}
              <div className="text-[11px] mt-0.5 flex items-center gap-1.5 flex-wrap" style={{ color: C.inkFaint, fontFamily: MONO }}>
                {item.publisher && <span>{item.publisher}</span>}
                {item.publisher && item.date && <span>•</span>}
                {item.date && <span>{String(item.date).slice(0, 10)}</span>}
              </div>
            </li>
          ))}
        </ul>
      )}
      {errors.length > 0 && (
        <ul className="mt-2 flex flex-col gap-1">
          {errors.map((error, i) => (
            <li key={i} className="text-[11px]" style={{ color: C.warn, fontFamily: BODY }}>{formatOnlineError(error)}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

function ClaimConfidenceBreakdown({ claim }) {
  const confidence = Number.isFinite(Number(claim.confidence)) ? Math.max(0, Math.min(100, Number(claim.confidence))) : null;
  const semanticScore = Number.isFinite(Number(claim.embeddingScore)) && claim.embeddingScore !== null ? Number(claim.embeddingScore) : null;
  const semanticWidth = semanticScore == null ? 0 : Math.max(0, Math.min(100, semanticScore * 100));
  return (
    <section className="fl-confidence-breakdown mt-3" aria-label="Confidence and evidence signals">
      <div className="fl-confidence-heading"><div><span>RESULT SIGNALS</span><h4><span className="fl-heading-icon is-info" aria-hidden="true"><Sparkles /></span><span>Confidence and evidence match</span></h4></div><span className="fl-confidence-verdict">{claim.verdict || "Reviewed"}</span></div>
      <div className="fl-confidence-grid">
        <div className="fl-confidence-signal fl-confidence-model">
          <div className="fl-confidence-signal-top"><span>MODEL ASSESSMENT</span><b>{confidence == null ? "Not reported" : `${confidence}%`}</b></div>
          <div className="fl-confidence-track"><i style={{ width: `${confidence ?? 0}%` }} /></div>
          <p>Confidence in the model’s selected verdict</p>
        </div>
        <div className="fl-confidence-signal fl-confidence-semantic">
          <div className="fl-confidence-signal-top"><span>SEMANTIC MATCH</span><b>{semanticScore == null ? "Not reported" : semanticScore.toFixed(4)}</b></div>
          <div className="fl-confidence-track"><i style={{ width: `${semanticWidth}%` }} /></div>
          <p>{semanticScore == null ? "No embedding score was returned" : "Embedding similarity on a visual 0 to 1 scale"}</p>
        </div>
        <div className="fl-confidence-signal fl-confidence-keyword">
          <div className="fl-confidence-signal-top"><span>KEYWORD MATCH</span><b>{claim.bm25Score == null ? "Not reported" : Number(claim.bm25Score).toFixed(4)}</b></div>
          <div className="fl-confidence-raw"><Database className="w-4 h-4" /><span>{claim.bm25Score == null ? "No BM25 score was returned" : "BM25 retrieval score, raw scale"}</span></div>
        </div>
      </div>
      <p className="fl-confidence-caveat">These are separate signals, not parts of a combined percentage. Model confidence is not the probability that a claim is true. Retrieval scores measure matching, not source reliability.</p>
    </section>
  );
}

function EvidenceComparison({ claim }) {
  const evidence = claim.evidence || "";
  const hasVerdictEvidence = claim.verdict === "Supported" || claim.verdict === "Refuted";
  const commonWords = new Set("the a an and or but is are was were be been being in on at to for of with this that these those it its as by from has have had do does did not no yes we they he she their our you your about into over under after before can could will would should may might who what when where why how said says claim fact evidence source according there then than also his her que de la el los las y en un una es son fue para por con del se le les lo al hacia sido ha han sí su sus como este esta یہ ہے ہیں تھا تھی کے کا کی کو سے میں پر اور یا ایک اس وہ نہ بھی جو لیے".split(/\s+/));
  const tokenize = (value) => [...value.matchAll(/[\p{L}\p{N}]+(?:['’][\p{L}\p{N}]+)*/gu)].map((match) => ({
    text: match[0],
    start: match.index,
    end: match.index + match[0].length,
    normalized: match[0].normalize("NFKC").toLocaleLowerCase(),
  }));
  const claimText = (claim.textUr ? claim.text : claim.resolvedText || claim.text) || "";
  const claimTokens = tokenize(claimText);
  const evidenceTokens = tokenize(evidence);
  const usefulTerms = (tokens) => new Set(tokens.map((token) => token.normalized).filter((word) => word.length > 1 && !commonWords.has(word)));
  const claimTerms = usefulTerms(claimTokens);
  const evidenceTerms = usefulTerms(evidenceTokens);
  const sharedTerms = new Set([...claimTerms].filter((word) => evidenceTerms.has(word)));
  const claimOnly = [...claimTerms].filter((word) => !evidenceTerms.has(word));
  const evidenceOnly = [...evidenceTerms].filter((word) => !claimTerms.has(word));
  const renderHighlighted = (value, tokens, side) => {
    const parts = [];
    let cursor = 0;
    tokens.forEach((token, index) => {
      if (token.start > cursor) parts.push(<span key={`${side}-gap-${cursor}`}>{value.slice(cursor, token.start)}</span>);
      const termClass = !hasVerdictEvidence ? "" : sharedTerms.has(token.normalized) ? "is-shared" : side === "claim" && claimOnly.includes(token.normalized) ? "is-claim-only" : side === "evidence" && evidenceOnly.includes(token.normalized) ? "is-evidence-only" : "";
      parts.push(<span key={`${side}-word-${index}`} className={termClass ? `fl-evidence-term ${termClass}` : undefined}>{token.text}</span>);
      cursor = token.end;
    });
    if (cursor < value.length) parts.push(<span key={`${side}-tail`}>{value.slice(cursor)}</span>);
    return parts;
  };
  const noRelevantPassage = !hasVerdictEvidence;
  return (
    <section className="fl-evidence-comparison mt-3" aria-label="Claim and evidence comparison">
      <div className="fl-evidence-comparison-head">
        <div><span>EVIDENCE COMPARISON</span><h4><span className="fl-heading-icon" aria-hidden="true"><FileText /></span><span>Read the claim beside its record</span></h4></div>
        <span className={`fl-evidence-relation ${claim.verdict === "Supported" ? "is-supported" : claim.verdict === "Refuted" ? "is-refuted" : "is-inconclusive"}`}>{claim.verdict || "Not Enough Evidence"}</span>
      </div>
      <div className={`fl-evidence-pair${noRelevantPassage ? " has-no-decision-passage" : ""}`}>
        <article className="fl-evidence-side claim-side">
          <header><span className="fl-evidence-side-mark">A</span><span>CLAIM</span></header>
          <p dir={claim.textUr ? "rtl" : "auto"}>{renderHighlighted(claimText, claimTokens, "claim")}</p>
        </article>
        <div className="fl-evidence-connector" aria-hidden="true"><ArrowRight /></div>
        <article className="fl-evidence-side passage-side">
          <header><span className="fl-evidence-side-mark"><Database className="w-3.5 h-3.5" /></span><span>{noRelevantPassage ? "EVIDENCE SEARCH OUTCOME" : "RETRIEVED PASSAGE"}</span></header>
          <p dir={claim.textUr && claim.evidence?.match(/[\u0600-\u06FF]/) ? "rtl" : "auto"}>{noRelevantPassage ? "No retrieved passage was considered relevant enough to decide this claim." : renderHighlighted(evidence, evidenceTokens, "evidence")}</p>
          {!noRelevantPassage && <small>{claim.sourceTitle || claim.source || "Evidence corpus"}</small>}
        </article>
      </div>
      {!noRelevantPassage && <>
        <div className="fl-evidence-legend"><span><i className="is-shared" /> Shared terms</span><span><i className="is-claim-only" /> Claim only</span><span><i className="is-evidence-only" /> Passage only</span></div>
        <p className="fl-evidence-overlap-note"><b>{sharedTerms.size} shared terms</b><span> {claimOnly.length} claim only · {evidenceOnly.length} passage only</span>. Word overlap is a visual aid. The verdict comes from the model’s contextual comparison, not matching words alone.</p>
      </>}
      {noRelevantPassage && <p className="fl-evidence-overlap-note">There is no decision passage to compare. The claim remains inconclusive because the retrieved material did not provide enough relevant evidence.</p>}
      {claim.tenseNote && <p className="fl-evidence-overlap-note"><b>TENSE SIGNAL</b><span> {claim.tenseNote}</span></p>}
    </section>
  );
}

function SourceQualityPanel({ claim }) {
  return (
    <section className="fl-source-quality mt-3" aria-label="Evidence source details">
      <div className="fl-source-quality-head">
        <div className="fl-source-quality-icon"><ShieldCheck className="w-4 h-4" /></div>
        <div>
          <p className="fl-source-quality-kicker">EVIDENCE RECEIPT</p>
          <h4>What FactLens used</h4>
        </div>
        <span className="fl-source-quality-tag">{claim.verdict || "Reviewed"}</span>
      </div>
      <div className="fl-source-quality-meta">
        <div><span>Collection</span><b>{claim.source || "Local evidence corpus"}</b></div>
        {claim.sourceTitle && <div><span>Record</span><b>{claim.sourceTitle}</b></div>}
        {claim.sourceId && <div><span>Record ID</span><b>{claim.sourceId}</b></div>}
        <div><span>Publisher</span><b>Not supplied in corpus metadata</b></div>
        <div><span>Publication date</span><b>Not supplied in corpus metadata</b></div>
      </div>
      {claim.reason && <p className="fl-source-quality-reason"><Sparkles className="w-3.5 h-3.5" /><span><b>Why this verdict</b> {claim.reason}</span></p>}
    </section>
  );
}

function ClaimTimeline({ claim }) {
  const [selected, setSelected] = useState(0);
  const hasDecision = claim.verdict === "Supported" || claim.verdict === "Refuted";
  const stages = [
    {
      label: "Claim extracted",
      icon: FileText,
      detail: claim.resolvedText && claim.resolvedText !== claim.text
        ? `FactLens read “${claim.text}” as “${claim.resolvedText}”.`
        : `FactLens isolated this statement for review: “${claim.text}”`,
    },
    {
      label: "Evidence retrieved",
      icon: Database,
      detail: claim.evidence && !claim.evidence.startsWith("No ")
        ? `The closest passage came from ${claim.source || "the evidence corpus"}. ${claim.sourceTitle ? `Record: ${claim.sourceTitle}.` : ""}`
        : claim.evidence || "No matching passage was available for this claim.",
    },
    {
      label: "Context reviewed",
      icon: Globe2,
      detail: claim.reason || (claim.onlineChecked
        ? "Online coverage and published fact check ratings were also checked for this claim."
        : "The claim and retrieved information were reviewed together before deciding."),
    },
    {
      label: "Verdict reached",
      icon: ShieldCheck,
      detail: `${claim.verdict || "Not Enough Evidence"} with ${claim.confidence ?? 0}% model confidence. Confidence describes the model assessment, not certainty about the whole topic.`,
    },
  ];
  return (
    <section className="fl-claim-timeline mt-3" aria-label="Claim review timeline">
      <div className="fl-claim-timeline-title">
        <div><span>THE CLAIM JOURNEY</span><h4>From statement to verdict</h4></div>
        <span className="fl-timeline-complete"><CheckCircle2 className="w-3.5 h-3.5" /> Review complete</span>
      </div>
      <div className="fl-timeline-steps" role="group" aria-label="Claim review steps">
        {stages.map((stage, index) => {
          const Icon = stage.icon;
          return (
            <button key={stage.label} type="button" aria-pressed={selected === index} onClick={() => setSelected(index)} className={`fl-timeline-step${selected === index ? " is-selected" : ""}`}>
              <span className="fl-timeline-step-icon"><Icon /></span>
              <span className="fl-timeline-step-copy"><small>STEP {String(index + 1).padStart(2, "0")}</small><b>{stage.label}</b></span>
              <CheckCircle2 className="fl-timeline-check" />
            </button>
          );
        })}
      </div>
      <div className="fl-timeline-detail" key={selected}>
        <span className="fl-timeline-detail-mark">{selected === 3 ? "✦" : `0${selected + 1}`}</span>
        <div><b>{stages[selected].label}</b><p>{stages[selected].detail}</p></div>
      </div>
      {!hasDecision && <p className="fl-timeline-limit">FactLens could not find enough relevant evidence to make a supported or refuted decision.</p>}
    </section>
  );
}

function BilingualClaimView({ claim }) {
  const [open, setOpen] = useState(false);
  const [translation, setTranslation] = useState(null);
  const [speaking, setSpeaking] = useState(null);
  const [audioNotice, setAudioNotice] = useState("");
  const speechId = useRef(0);
  const isUrduInput = !!claim.textUr;

  useEffect(() => {
    if (!open || isUrduInput || translation || !claim.text || !claim.evidence) return undefined;
    const controller = new AbortController();
    const apiBase = import.meta.env.VITE_API_URL || "http://localhost:8000";
    fetch(`${apiBase}/api/translate`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      signal: controller.signal,
      body: JSON.stringify({ texts: [claim.text, claim.evidence], source_lang: "en", target_lang: "ur" }),
    }).then((response) => {
      if (!response.ok) throw new Error("Translation service unavailable");
      return response.json();
    }).then((data) => {
      if (Array.isArray(data.translations) && data.translations.length === 2) setTranslation({ claim: data.translations[0], evidence: data.translations[1] });
      else setTranslation({ error: true });
    }).catch((error) => {
      if (error.name !== "AbortError") setTranslation({ error: true });
    });
    return () => controller.abort();
  }, [open, isUrduInput, claim.text, claim.evidence]);

  const englishClaim = isUrduInput ? (claim.resolvedText || claim.textEn || claim.text) : claim.text;
  const urduClaim = isUrduInput ? claim.text : translation?.claim;
  const englishEvidence = claim.evidenceEn || claim.evidence;
  const urduEvidence = isUrduInput ? (claim.evidenceUrPending ? null : claim.evidence) : translation?.evidence;
  const loading = !isUrduInput && open && !translation && !!claim.text && !!claim.evidence;
  const error = !isUrduInput && translation?.error;
  const canReadUrdu = !!urduClaim && (!!urduEvidence || !claim.evidence);

  const readResult = (language) => {
    if (!("speechSynthesis" in window) || !("SpeechSynthesisUtterance" in window)) {
      setAudioNotice("Read aloud is not available in this browser.");
      return;
    }
    const synth = window.speechSynthesis;
    if (speaking === language) {
      speechId.current += 1;
      synth.cancel();
      setSpeaking(null);
      return;
    }
    const isUrdu = language === "ur";
    const verdict = isUrdu ? (claim.verdictUr || claim.verdict) : claim.verdict;
    const reason = isUrdu ? (claim.reason || claim.reasonEn) : (claim.reasonEn || claim.reason);
    const parts = isUrdu
      ? [urduClaim, verdict, reason, urduEvidence]
      : [englishClaim, verdict, reason, englishEvidence];
    const utterance = new SpeechSynthesisUtterance(parts.filter(Boolean).join(". "));
    const voices = synth.getVoices();
    const voice = isUrdu
      ? voices.find((item) => item.lang.toLocaleLowerCase().startsWith("ur"))
      : voices.find((item) => item.lang.toLocaleLowerCase().startsWith("en-us")) || voices.find((item) => item.lang.toLocaleLowerCase().startsWith("en"));
    utterance.lang = isUrdu ? "ur-PK" : "en-US";
    if (voice) utterance.voice = voice;
    utterance.rate = 0.94;
    const currentSpeechId = ++speechId.current;
    utterance.onend = () => { if (speechId.current === currentSpeechId) setSpeaking(null); };
    utterance.onerror = () => { if (speechId.current === currentSpeechId) { setSpeaking(null); setAudioNotice("The selected voice could not read this text."); } };
    setAudioNotice(isUrdu && !voice ? "No Urdu voice was found. Your device may use its default voice." : "");
    synth.cancel();
    setSpeaking(language);
    synth.speak(utterance);
  };

  return (
    <section className="fl-bilingual-view mt-3">
      <button type="button" className="fl-bilingual-toggle" aria-expanded={open} onClick={() => { if (open) setTranslation(null); setOpen(!open); }}>
        <Languages /><span>{open ? "Hide bilingual view" : "Show Urdu and English"}</span><ChevronDown className={open ? "is-open" : ""} />
      </button>
      {open && <div className="fl-bilingual-content">
        <div className="fl-bilingual-heading"><span>CLAIM AND EVIDENCE</span><p>{isUrduInput ? "Original Urdu beside the English reading" : "English beside an Urdu translation"}</p></div>
        <div className="fl-read-aloud-controls">
          <span>READ THIS CLAIM</span>
          <button type="button" onClick={() => readResult("en")}><Volume2 />{speaking === "en" ? "Stop English" : "Listen in English"}</button>
          <button type="button" onClick={() => readResult("ur")} disabled={!canReadUrdu || !!loading}><Volume2 />{speaking === "ur" ? "Stop Urdu" : loading ? "Preparing Urdu" : "Listen in Urdu"}</button>
        </div>
        {audioNotice && <p className="fl-bilingual-status">{audioNotice}</p>}
        <div className="fl-bilingual-row">
          <article className="fl-language-card urdu-card" dir="rtl"><span>اردو</span><p>{urduClaim || (loading ? "ترجمہ تیار ہو رہا ہے" : error ? "ترجمہ دستیاب نہیں" : "اردو متن دستیاب نہیں")}</p></article>
          <article className="fl-language-card english-card" dir="ltr"><span>ENGLISH CLAIM</span><p>{englishClaim || "English text unavailable"}</p></article>
        </div>
        <div className="fl-bilingual-row evidence-row">
          <article className="fl-language-card urdu-card" dir="rtl"><span>اردو ثبوت</span><p>{urduEvidence || (claim.evidenceUrPending ? "ثبوت کا ترجمہ تیار ہو رہا ہے" : loading ? "ترجمہ تیار ہو رہا ہے" : error ? "ترجمہ دستیاب نہیں" : "اردو ثبوت دستیاب نہیں")}</p></article>
          <article className="fl-language-card english-card" dir="ltr"><span>ENGLISH EVIDENCE</span><p>{englishEvidence || "Evidence unavailable"}</p></article>
        </div>
        {loading && <p className="fl-bilingual-status"><Loader2 className="animate-spin" /> Preparing Urdu translations…</p>}
        {error && <p className="fl-bilingual-status is-error">Translation could not be loaded. The English result is still available above.</p>}
      </div>}
    </section>
  );
}

function EvidenceDisagreementPanel({ claim }) {
  const conflicts = (claim.evidenceConflicts || []).filter((item) => item?.evidence && ["Supported", "Refuted"].includes(item.verdict));
  const mainVerdict = ["Supported", "Refuted"].includes(claim.verdict) ? claim.verdict : null;
  const sides = mainVerdict
    ? [{ verdict: mainVerdict, evidence: claim.evidence, source: claim.sourceTitle || claim.source || "Primary evidence", confidence: claim.confidence }, ...conflicts]
    : ["Supported", "Refuted"].map((verdict) => conflicts.find((item) => item.verdict === verdict)).filter(Boolean);
  if (!sides.some((side) => side.verdict === "Supported") || !sides.some((side) => side.verdict === "Refuted")) return null;
  const titleFor = (verdict) => verdict === "Supported" ? "Supports the claim" : "Contradicts the claim";
  return (
    <section className="fl-disagreement" aria-label="Evidence disagreement review">
      <header className="fl-disagreement-head">
        <span className="fl-disagreement-icon" aria-hidden="true">⇄</span>
        <div><span>CONFLICTING EVIDENCE</span><h4>Sources reach different conclusions</h4></div>
        <b>{sides.length} passages</b>
      </header>
      <p className="fl-disagreement-note">Retrieved passages received opposing model verdicts. The result above remains the analyzer’s overall assessment; compare each passage and source before drawing a conclusion.</p>
      <div className="fl-disagreement-grid">
        {sides.map((side, index) => (
          <article key={`${side.sourceId || side.source || side.verdict}-${index}`} className={`fl-disagreement-side ${side.verdict === "Supported" ? "is-support" : "is-refute"}`}>
            <header><span>{side.verdict === "Supported" ? "✓" : "!"}</span><b>{titleFor(side.verdict)}</b>{side.confidence != null && <small>{side.confidence}% model confidence</small>}</header>
            <p dir="auto">{side.evidence}</p>
            <footer><span>RETRIEVED SOURCE</span><b>{side.sourceTitle || side.source || "Evidence corpus"}</b>{side.sourceId && <small>Record {side.sourceId}</small>}</footer>
          </article>
        ))}
      </div>
    </section>
  );
}

function VerdictNextEvidence({ claim, isUrdu }) {
  const hasConflict = (claim.evidenceConflicts || []).some((item) => item?.evidence);
  const hasRelatedContext = (claim.relatedEvidence || []).length > 0;
  const topic = `${claim.textEn || ""} ${claim.text || ""}`.toLowerCase();
  const healthClaim = /\b(vaccine|medical|health|disease|clinical|treatment|medicine|symptom)\b/i.test(topic) || /(مریض|صحت|ویکسین|علاج)/.test(topic);
  const advice = hasConflict
    ? isUrdu
      ? "دستیاب ذرائع ایک دوسرے سے متفق نہیں۔ ایسا بنیادی اور تاریخ شدہ ماخذ جو اسی متنازعہ نکتے کو براہ راست واضح کرے، نتیجہ بدل سکتا ہے۔"
      : "Retrieved passages disagree. A dated primary source that directly addresses the disputed detail could help resolve the result."
    : hasRelatedContext
      ? isUrdu
        ? "متعلقہ پس منظر ملا ہے، مگر وہ اس دعوے کی براہ راست تصدیق نہیں کرتا۔ ایسا ماخذ تلاش کریں جو دعوے کے عین واقعے، عدد یا تاریخ کو واضح کرے۔"
        : "Related background was found, but it does not directly verify this claim. Look for a source that addresses the exact event, figure, or date stated."
      : isUrdu
        ? "موجودہ تلاش میں ایسا براہ راست ثبوت نہیں ملا جو دعوے کی تصدیق یا تردید کرے۔ دعوے کے اہم نکتے کو واضح کرنے والا بنیادی ماخذ مددگار ہوگا۔"
        : "The retrieved sources do not directly confirm or contradict this claim. A primary source that addresses its key detail would help."
  const sourceHint = healthClaim
    ? isUrdu ? "سرکاری طبی رہنمائی، کلینیکل تحقیق، یا اصل آزمائشی اعدادوشمار۔" : "Official health guidance, a clinical study, or original trial data."
    : isUrdu ? "اصل سرکاری ریکارڈ، معتبر دستاویز، یا براہ راست متعلقہ بنیادی ماخذ۔" : "An official record, original document, or other primary source directly related to the claim.";

  return (
    <aside className="fl-verdict-next-evidence" aria-label={isUrdu ? "نتیجہ بدلنے کے لیے درکار ثبوت" : "Evidence that could change this verdict"}>
      <span className="fl-verdict-next-icon" aria-hidden="true"><Search /></span>
      <div className="fl-verdict-next-copy" dir={isUrdu ? "rtl" : "ltr"}>
        <span>{isUrdu ? "اگلا ثبوت جسے دیکھنا چاہیے" : "NEXT EVIDENCE TO CHECK"}</span>
        <h4>{isUrdu ? "کون سا ثبوت یہ نتیجہ بدل سکتا ہے؟" : "What could change this verdict?"}</h4>
        <p>{advice}</p>
        <div><b>{isUrdu ? "مفید اگلا ماخذ" : "Useful next source"}</b><span>{sourceHint}</span></div>
      </div>
    </aside>
  );
}

function SubClaimCard({ claim, index, selected = false, onSelect }) {
  const [open, setOpen] = useState(index === 0);
  const isOpinion = claim.status === "Opinion";
  const isNonCheckable = claim.status === "Non-Checkable";
  const isUrdu = !!claim.textUr;
  return (
    <div className={`fl-claim-card rounded-xl overflow-hidden${selected ? " is-keyboard-selected" : ""}`} style={{ border: selected ? `2px solid ${C.brand}` : `1px solid ${C.line}`, backgroundColor: C.paperRaised, boxShadow: selected ? `0 0 0 3px ${C.brandSoft}` : "none" }}>
      <button data-claim-index={index} aria-expanded={open} aria-controls={`claim-details-${index}`} onFocus={onSelect} onClick={() => setOpen((o) => !o)} className="fl-claim-row w-full flex items-center justify-between gap-3 px-4 py-3.5 text-left">
        <div className="flex items-center gap-3 min-w-0">
          <span className="shrink-0 text-xs font-bold w-5" style={{ fontFamily: MONO, color: C.inkFaint }}>{String(index + 1).padStart(2, "0")}</span>
          <span className="fl-claim-title truncate" style={{ color: C.ink, fontFamily: BODY }} dir="auto">{claim.text}</span>
        </div>
        <div className="flex items-center gap-2 shrink-0">
                {isOpinion ? <OpinionPill label={claim.statusUr || "Opinion"} /> : isNonCheckable ? <NonCheckablePill label={claim.statusUr || "Not Checkable"} /> : <VerdictPill verdict={claim.verdict} verdictUr={claim.verdictUr} />}
          <ChevronDown className="w-4 h-4" style={{ color: C.inkFaint, transform: open ? "rotate(0deg)" : "rotate(-90deg)", transition: "transform 0.2s ease" }} />
        </div>
      </button>
      {open && (
        <div id={`claim-details-${index}`} className="fl-expand fl-claim-details px-4 pb-4 pt-1 ml-8" style={{ borderTop: `1px solid ${C.line}` }}>
          {claim.sourceText && (
            <div className="mt-2.5 mb-2 p-2 rounded text-sm" style={{ backgroundColor: C.paperSoft, border: `1px solid ${C.line}` }}>
              <span className="block text-xs font-mono mb-1" style={{ color: C.inkFaint }}>Your original sentence</span>
              <span style={{ color: C.ink, fontFamily: BODY }} dir={textDir(claim.sourceText)}>{claim.sourceText}</span>
            </div>
          )}
          {isUrdu && claim.textEn && claim.textEn !== claim.text && (
            <div className="mt-2.5 mb-2 p-2 rounded text-xs" style={{ backgroundColor: C.paperSoft, border: `1px solid ${C.line}` }}>
              <span className="mr-1.5 font-mono" style={{ color: C.inkFaint }}>English pipeline text:</span>
              <span className="italic" style={{ color: C.ink }}>"{claim.textEn}"</span>
            </div>
          )}
          {isOpinion ? (
            <p className="text-sm leading-relaxed pt-3" style={{ color: C.inkSoft, fontFamily: BODY }} dir={isUrdu ? "rtl" : "ltr"}>
              {claim.reason || "رائے، ذاتی نقطہ نظر ہے، اس لیے اس کی حقائق کی بنیاد پر تصدیق نہیں کی جائے گی۔"}
            </p>
          ) : isNonCheckable ? (
            <div className="pt-3 flex flex-col gap-1.5">
              <p className="text-xs font-semibold" style={{ color: C.warn, fontFamily: MONO }}>
                {claim.statusUr ? `${claim.statusUr} (Not Checkable)` : "Not Checkable Input"}
              </p>
              <p className="text-sm leading-relaxed" style={{ color: C.inkSoft, fontFamily: BODY }} dir={isUrdu ? "rtl" : "ltr"}>
                {claim.reason || "Sentence fragment, question, or incomplete statement. It does not form a checkable factual claim."}
              </p>
            </div>
          ) : (
            <>
              <p className="text-xs font-semibold pt-3 mb-2" style={{ color: C.supported, fontFamily: BODY }}>
                {isUrdu ? "حقائق پر مبنی دعویٰ۔ ثبوت اور تصدیق کا عمل مکمل" : "Factual claim, sent for verification."}
              </p>
              {claim.resolvedText && claim.resolvedText.trim () !== claim.text.trim () && (
                <div className="mb-3 flex flex-col gap-1">
                  <span className="text-xs" style={{ color: C.inkFaint, fontFamily: MONO }}>as written: <span style={{ color: C.inkSoft }}>{claim.text}</span></span>
                  <span className="text-xs" style={{ color: C.info, fontFamily: MONO }}>resolved: <span style={{ fontWeight: 600 }}>{claim.resolvedText}</span></span>
                </div>
              )}
              {claim.note && <p className="text-xs italic mb-2.5" style={{ color: C.inkFaint, fontFamily: BODY }}>{claim.note}</p>}
              <ClaimTimeline claim={claim} />
              <EvidenceDisagreementPanel claim={claim} />
              <BilingualClaimView claim={claim} />
              <EvidenceComparison claim={claim} />
              <ClaimConfidenceBreakdown claim={claim} />
              <SourceQualityPanel claim={claim} />
              {claim.verdict === "Not Enough Evidence" && <VerdictNextEvidence claim={claim} isUrdu={isUrdu} />}
              {isUrdu && claim.evidenceEn && claim.evidenceEn !== claim.evidence && (
                <p className="text-xs italic mt-1" style={{ color: C.inkFaint, fontFamily: BODY }}>
                  Source passage (EN): "{claim.evidenceEn}"
                </p>
              )}
              {claim.searchTrail && <SearchTrail steps={claim.searchTrail} />}
              <OnlineContext claim={claim} />
              {claim.verdict === "Not Enough Evidence" && claim.relatedEvidence && claim.relatedEvidence.length > 0 && (
                <div className="mt-3 p-3 rounded-lg" style={{ backgroundColor: C.paperSoft, border: `1px solid ${C.line}` }}>
                  <p className="text-xs font-semibold mb-1" style={{ color: C.info, fontFamily: MONO }}>
                    {isUrdu ? "متعلقہ معلومات" : "Related information"}
                  </p>
                  <p className="text-xs italic mb-2" style={{ color: C.inkFaint, fontFamily: BODY }}>
                    {isUrdu ? "یہ معلومات دعوے کا فیصلہ نہیں کرتیں۔" : "About the same subject, but does not settle the claim."}
                  </p>
                  <ul className="flex flex-col gap-2">
                    {claim.relatedEvidence.map((item, i) => (
                      <li key={i} className="text-sm leading-relaxed" style={{ color: C.inkSoft, fontFamily: BODY }}>
                        {item.text}
                        <span className="ml-1.5 text-xs font-mono" style={{ color: C.info }}>({item.source})</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}

function TechDetails({ data, isHate = false }) {
  const isUrdu = data.language === "ur";
  const rows = isHate
    ? [
        ["Model Architecture", "Fine tuned contextual transformer (HateXplain baseline: Hate / Offensive / Normal)"],
        ["Target Identification", data.target || "Demographic / identity category mapping"],
        ["Contextual Cues", "Model relevant token attribution highlights accompanying the classification decision"],
        ["Evaluation Suite", "HateCheck diagnostic test suite to ensure benign identity mentions are not falsely flagged"],
        ["Timeline Status", "Scheduled for Phase 1 Iteration 3 / FYP 2 development as committed in approved proposal"],
      ]
    : [
        ...(isUrdu ? [
          ["Input Language", "Urdu (اردو), detected automatically"],
          ["Cross Lingual Processing", "Neural translation to English for retrieval and bilingual response mapping"],
        ] : []),
        ["Coreference links", data.corefResolutions.length ? data.corefResolutions.map((c) => `"${c.from}" → "${c.to}"`).join("; ") : "No pronouns required resolution in this text"],
        ["Fact vs opinion", `${data.subClaims.filter((c) => c.status === "Fact").length} factual assertions, ${data.subClaims.filter((c) => c.status === "Opinion").length} opinions${data.subClaims.some((c) => c.status === "Non-Checkable") ? `, ${data.subClaims.filter((c) => c.status === "Non-Checkable").length} not checkable` : ""}`],
        ["Claim extraction", `${data.subClaims.length} sentence-level claims extracted using spaCy boundary detection`],
        ["Coreference model", "LingMessCoref (Longformer model coreference resolution)"],
        ["Evidence retrieval", "Hybrid search: BM25Plus lexical match + BAAI bge base en 1.5 dense retrieval"],
        ["Verification engine", "DeBERTa v3 NLI cross encoder"],
        ["Evidence sources", isUrdu ? "Unified benchmark and regional Urdu corpus (Urdu News Augmented, UrduFactCheck, ULNC, Ax to Grind Urdu, FEVER, SciFact, AVeriTeC)" : "Unified benchmark corpus (SciFact, FEVER 2018, FEVER 2.0, FEVEROUS, AVeriTeC)"],
      ];
  const categories = isHate
    ? [
        { number: "01", title: "Classification setup", icon: ShieldCheck, keys: ["Model Architecture", "Target Identification", "Contextual Cues"] },
        { number: "02", title: "Evaluation and status", icon: Activity, keys: ["Evaluation Suite", "Timeline Status"] },
      ]
    : [
        { number: "01", title: "Understand the claim", icon: FileText, keys: ["Input Language", "Cross Lingual Processing", "Coreference links", "Fact vs opinion", "Claim extraction", "Coreference model"] },
        { number: "02", title: "Retrieve and verify", icon: Network, keys: ["Evidence retrieval", "Verification engine"] },
        { number: "03", title: "Evidence library", icon: Database, keys: ["Evidence sources"] },
      ];
  const rowMap = new Map(rows);
  return (
    <div className={`fl-tech-map${isHate ? " is-hate" : ""}`}>
      <div className="fl-tech-map-head">
        <div><span className="fl-tech-map-kicker">SYSTEM TRACE</span><h3>{isHate ? "Language review stack" : "How this result was produced"}</h3><p>{isHate ? "Model and evaluation details for the language analysis." : "A compact view of the models and evidence path used for this case."}</p></div>
        <span className="fl-tech-map-count"><Activity /> {rows.length} details</span>
      </div>
      {!isHate && <div className="fl-tech-route" aria-label="Claim understanding, evidence retrieval, verification">
        {categories.map(({ number, title, icon: Icon }, index) => <div key={number} className="fl-tech-route-step"><span className="fl-tech-route-icon"><Icon /></span><span><small>STAGE {number}</small><b>{title}</b></span>{index < categories.length - 1 && <i aria-hidden="true" />}</div>)}
      </div>}
      <div className="fl-tech-groups">
        {categories.map(({ number, title, icon: Icon, keys }) => {
          const items = keys.filter((label) => rowMap.has(label)).map((label) => [label, rowMap.get(label)]);
          if (!items.length) return null;
          return <section className="fl-tech-group" key={number}>
            <header><span>{number}</span><Icon /><h4>{title}</h4><i /></header>
            <div className="fl-tech-group-grid">{items.map(([label, value]) => <article className="fl-tech-item" key={label}><span>{label}</span><p>{value}</p></article>)}</div>
          </section>;
        })}
      </div>
    </div>
  );
}

function CopyButton({ getText, onCopied }) {
  return (
    <button
      onClick={() => { navigator.clipboard?.writeText(getText()); onCopied("Report copied"); }}
      className="fl-icon-btn inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold shrink-0"
      style={{ color: C.inkSoft, border: `1px solid ${C.line}`, fontFamily: BODY, backgroundColor: C.paperRaised }}
    >
      <Copy className="w-3.5 h-3.5" />
      Copy report
    </button>
  );
}

function ClaimExplorer({ claims }) {
  const [verdictFilter, setVerdictFilter] = useState("all");
  const [evidenceFilter, setEvidenceFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [selectedClaimIndex, setSelectedClaimIndex] = useState(null);
  const listRef = useRef(null);
  const normalizedQuery = query.trim().toLocaleLowerCase();
  const visibleClaims = claims.map((claim, index) => ({ claim, index })).filter(({ claim }) => {
    const verdict = claim.status === "Opinion" ? "Opinion" : claim.status === "Non-Checkable" ? "Not Checkable" : claim.verdict || "Not Enough Evidence";
    const hasDecisionEvidence = claim.status === "Fact" && (claim.verdict === "Supported" || claim.verdict === "Refuted");
    const verdictMatches = verdictFilter === "all" || verdict === verdictFilter;
    const evidenceMatches = evidenceFilter === "all" || (evidenceFilter === "used" ? hasDecisionEvidence : !hasDecisionEvidence);
    const searchable = [claim.text, claim.textEn, claim.resolvedText, claim.evidence, claim.evidenceEn, claim.source, claim.sourceTitle, claim.reason].filter(Boolean).join(" ").toLocaleLowerCase();
    return verdictMatches && evidenceMatches && (!normalizedQuery || searchable.includes(normalizedQuery));
  });
  const selectedPosition = Math.max(0, visibleClaims.findIndex(({ index }) => index === selectedClaimIndex));
  const moveSelection = (position) => {
    const next = visibleClaims[position];
    if (!next) return;
    setSelectedClaimIndex(next.index);
    requestAnimationFrame(() => listRef.current?.querySelector(`[data-claim-index="${next.index}"]`)?.focus());
  };
  const handleListKeyDown = (event) => {
    if (!visibleClaims.length) return;
    let targetPosition = null;
    if (event.key === "ArrowDown") targetPosition = event.target === listRef.current ? 0 : Math.min(selectedPosition + 1, visibleClaims.length - 1);
    else if (event.key === "ArrowUp") targetPosition = event.target === listRef.current ? visibleClaims.length - 1 : Math.max(selectedPosition - 1, 0);
    else if (event.key === "Home") targetPosition = 0;
    else if (event.key === "End") targetPosition = visibleClaims.length - 1;
    else if ((event.key === "Enter" || event.key === " ") && event.target === listRef.current) {
      event.preventDefault();
      listRef.current?.querySelector(`[data-claim-index="${visibleClaims[selectedPosition].index}"]`)?.click();
      return;
    }
    if (targetPosition != null) {
      event.preventDefault();
      moveSelection(targetPosition);
    }
  };
  const hasFilters = verdictFilter !== "all" || evidenceFilter !== "all" || query !== "";
  return (
    <div className="fl-claim-explorer">
      <div className="fl-claim-explorer-head"><div><span>CLAIM EXPLORER</span><h4><span className="fl-heading-icon" aria-hidden="true"><Search /></span><span>Find the part you want to inspect</span></h4></div><b>{visibleClaims.length} of {claims.length}</b></div>
      <div className="fl-claim-explorer-controls">
        <label className="fl-claim-search"><span>Topic or phrase</span><div><Search className="w-4 h-4" /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search claims, evidence, or sources" /></div></label>
        <label><span>Verdict</span><select value={verdictFilter} onChange={(event) => setVerdictFilter(event.target.value)}><option value="all">All results</option><option value="Supported">Supported</option><option value="Refuted">Refuted</option><option value="Not Enough Evidence">Not enough evidence</option><option value="Opinion">Opinion</option><option value="Not Checkable">Not checkable</option></select></label>
        <label><span>Evidence status</span><select value={evidenceFilter} onChange={(event) => setEvidenceFilter(event.target.value)}><option value="all">Any evidence status</option><option value="used">Decision passage used</option><option value="missing">No decision passage</option></select></label>
        {hasFilters && <button type="button" className="fl-claim-clear" onClick={() => { setVerdictFilter("all"); setEvidenceFilter("all"); setQuery(""); }}>Clear filters</button>}
      </div>
      <p className="fl-claim-keyboard-hint">Keyboard: focus this list, use ↑ and ↓ to move, then press Enter to open or close a claim.</p>
      <div ref={listRef} className="fl-claim-explorer-list" role="group" aria-label="Claim results. Use the up and down arrow keys to move, then press Enter to open a claim." tabIndex={0} onKeyDown={handleListKeyDown} aria-live="polite">
        {visibleClaims.length ? visibleClaims.map(({ claim, index }) => <SubClaimCard key={index} claim={claim} index={index} selected={index === (visibleClaims[selectedPosition]?.index ?? 0)} onSelect={() => setSelectedClaimIndex(index)} />) : (
          <div className="fl-claim-explorer-empty"><span>🔎</span><b>No claims match these filters</b><p>Try a shorter phrase or clear one of the filters.</p></div>
        )}
      </div>
    </div>
  );
}

function EvidenceNetwork({ claims }) {
  const [selected, setSelected] = useState(null);
  const sourceMap = new Map();
  const edges = [];
  const claimNodes = claims.map((claim, index) => {
    const isNotFact = claim.status === "Opinion" || claim.status === "Non-Checkable";
    const hasPassage = !!claim.evidence && !/^no\b/i.test(claim.evidence);
    let localSource;
    if (isNotFact) {
      localSource = { id: `status:${index}`, label: claim.status === "Opinion" ? "Opinion skipped" : "Not checkable", kind: "Not sent for verification", missing: true, evidence: claim.reason };
    } else if (!hasPassage) {
      localSource = { id: "status:no-passage", label: "No decision passage", kind: "Evidence gap", missing: true, evidence: claim.reason || claim.evidence };
    } else {
      const label = claim.sourceTitle || claim.source || "Evidence corpus";
      localSource = { id: `local:${label}`, label, kind: "Retrieved source", missing: false, evidence: claim.evidence, recordId: claim.sourceId };
    }
    const linkedSources = [localSource];
    (claim.onlineEvidence || []).forEach((item) => {
      const label = item.publisher || item.title || "Online context";
      linkedSources.push({ id: `online:${label}`, label, kind: "Online source", missing: false, contextual: true, item });
    });
    linkedSources.forEach((source) => {
      if (!sourceMap.has(source.id)) sourceMap.set(source.id, { ...source, claims: [], records: [] });
      const node = sourceMap.get(source.id);
      if (!node.claims.includes(index)) {
        node.claims.push(index);
        node.records.push({ claim, index, evidence: source.evidence, recordId: source.recordId, item: source.item });
      }
      edges.push({ claimIndex: index, sourceId: source.id, missing: source.missing, contextual: source.contextual, verdict: claim.verdict });
    });
    return { claim, index, sourceIds: linkedSources.map((source) => source.id), missing: !hasPassage && !isNotFact };
  });
  const sources = [...sourceMap.values()];
  const rowCount = Math.max(claimNodes.length, sources.length, 1);
  const rowGap = 94;
  const canvasHeight = 60 + rowCount * rowGap;
  const rowTop = (index) => 28 + index * rowGap;
  const selectedClaim = selected?.type === "claim" ? claimNodes.find((node) => node.index === selected.index) : null;
  const selectedSource = selected?.type === "source" ? sourceMap.get(selected.id) : null;
  const relatedEdges = selectedClaim ? edges.filter((edge) => edge.claimIndex === selectedClaim.index) : selectedSource ? edges.filter((edge) => edge.sourceId === selectedSource.id) : [];
  const focusEdge = (edge) => !selected || relatedEdges.includes(edge);
  const verdictTone = (edge) => edge.contextual ? "#2876a5" : edge.missing ? "#a77819" : edge.verdict === "Supported" ? "#25835a" : edge.verdict === "Refuted" ? "#c14954" : "#a77819";
  const describeSelection = () => {
    if (selectedClaim) {
      const linked = selectedClaim.sourceIds.map((id) => sourceMap.get(id)?.label).filter(Boolean);
      return `${linked.length ? `Connected to ${linked.join(", ")}` : "No source is connected"}. ${selectedClaim.missing ? "This claim has no decision passage." : "Select a source node to trace other claims that use it."}`;
    }
    if (selectedSource) return `${selectedSource.label} connects to ${selectedSource.claims.length} ${selectedSource.claims.length === 1 ? "claim" : "claims"}: ${selectedSource.claims.map((index) => `claim ${index + 1}`).join(", ")}.`;
    return "Select a claim or source node to trace its connections.";
  };
  return (
    <section className="fl-evidence-network" aria-label="Interactive evidence network">
      <div className="fl-evidence-network-head"><div><span>EVIDENCE NETWORK</span><h3><Network aria-hidden="true" />Claims connected to their sources</h3><p>Shared sources connect multiple claims. Blue links show online sources.</p></div><span className="fl-network-count">{claimNodes.length} claims · {sources.length} sources</span></div>
      <div className="fl-network-column-labels"><span>CLAIMS</span><span>SOURCE RECORDS</span></div>
      <div className="fl-evidence-network-scroll">
        <div className="fl-evidence-network-stage" style={{ height: canvasHeight }}>
          <svg className="fl-network-links" viewBox={`0 0 1000 ${canvasHeight}`} preserveAspectRatio="none" aria-hidden="true">
            {edges.map((edge, edgeIndex) => {
              const sourceIndex = sources.findIndex((source) => source.id === edge.sourceId);
              const y1 = rowTop(edge.claimIndex) + 31;
              const y2 = rowTop(sourceIndex) + 31;
              const active = focusEdge(edge);
              return <path key={`${edge.claimIndex}-${edge.sourceId}-${edgeIndex}`} d={`M 322 ${y1} C 490 ${y1}, 525 ${y2}, 694 ${y2}`} fill="none" stroke={verdictTone(edge)} strokeWidth={active ? 2.7 : 1.5} strokeDasharray={edge.missing ? "7 7" : edge.contextual ? "3 6" : undefined} opacity={active ? 0.72 : 0.08} className="fl-network-path" />;
            })}
          </svg>
          {claimNodes.map(({ claim, index, missing }) => {
            const tone = claim.status === "Opinion" ? "#2876a5" : claim.status === "Non-Checkable" ? "#a77819" : claim.verdict === "Supported" ? "#25835a" : claim.verdict === "Refuted" ? "#c14954" : "#a77819";
            const active = !selected || (selected.type === "claim" ? selected.index === index : sourceMap.get(selected.id)?.claims.includes(index));
            return <button type="button" key={`claim-${index}`} className={`fl-network-node fl-network-claim${active ? " is-active" : " is-muted"}${selected?.type === "claim" && selected.index === index ? " is-selected" : ""}`} style={{ top: rowTop(index), "--node-tone": tone }} onClick={() => setSelected(selected?.type === "claim" && selected.index === index ? null : { type: "claim", index })} aria-pressed={selected?.type === "claim" && selected.index === index}>
              <span className="fl-network-node-top"><b>CLAIM {String(index + 1).padStart(2, "0")}</b><i>{missing ? "EVIDENCE GAP" : claim.status === "Opinion" ? "OPINION" : claim.status === "Non-Checkable" ? "NOT CHECKABLE" : claim.verdict || "INCONCLUSIVE"}</i></span>
              <span className="fl-network-node-label" dir="auto">{claim.text}</span>
            </button>;
          })}
          {sources.map((source, index) => {
            const active = !selected || (selected.type === "source" ? selected.id === source.id : selectedClaim?.sourceIds.includes(source.id));
            return <button type="button" key={source.id} className={`fl-network-node fl-network-source${source.missing ? " is-gap" : source.contextual ? " is-context" : ""}${active ? " is-active" : " is-muted"}${selected?.type === "source" && selected.id === source.id ? " is-selected" : ""}`} style={{ top: rowTop(index), "--node-tone": source.contextual ? "#2876a5" : source.missing ? "#a77819" : "#25835a" }} onClick={() => setSelected(selected?.type === "source" && selected.id === source.id ? null : { type: "source", id: source.id })} aria-pressed={selected?.type === "source" && selected.id === source.id}>
              <span className="fl-network-node-top"><b>{source.contextual ? "ONLINE CONTEXT" : source.missing ? "REVIEW STATUS" : "EVIDENCE SOURCE"}</b><i>{source.claims.length} {source.claims.length === 1 ? "claim" : "claims"}</i></span>
              <span className="fl-network-node-label">{source.label}</span>
              <span className="fl-network-node-meta">{source.kind}{source.claims.length > 1 ? " · shared record" : ""}</span>
            </button>;
          })}
        </div>
      </div>
      <div className="fl-network-legend"><span><i className="is-supported" /> Supported</span><span><i className="is-refuted" /> Refuted</span><span><i className="is-context" /> Online context</span><span><i className="is-gap" /> No decision passage</span></div>
      <p className="fl-network-selection" aria-live="polite">{describeSelection()}</p>
      {selectedSource && <SourceInspector source={selectedSource} />}
      <p className="fl-network-caveat">A connection shows which retrieved record was associated with a claim. It does not prove source reliability. A clear published fact check rating can change a verdict, while GDELT needs two independent, strongly aligned headlines for a provisional signal.</p>
    </section>
  );
}

function SourceInspector({ source }) {
  const safeWebUrl = (value) => {
    try {
      const url = new URL(value);
      return ["https:", "http:"].includes(url.protocol) ? url.href : null;
    } catch {
      return null;
    }
  };
  const firstRecord = source.records[0];
  const onlineItem = firstRecord?.item;
  const description = onlineItem?.snippet || onlineItem?.description || onlineItem?.text;
  const url = safeWebUrl(onlineItem?.url);
  return (
    <aside className={`fl-source-inspector${source.contextual ? " is-context" : source.missing ? " is-gap" : ""}`} aria-label="Selected source details">
      <div className="fl-source-inspector-head">
        <span className="fl-source-inspector-icon"><Database aria-hidden="true" /></span>
        <div><span>{source.contextual ? "ONLINE CONTEXT" : source.missing ? "EVIDENCE STATUS" : "LOCAL EVIDENCE SOURCE"}</span><h4>{source.label}</h4></div>
        <b>{source.claims.length} {source.claims.length === 1 ? "linked claim" : "linked claims"}</b>
      </div>
      {source.contextual && onlineItem && <div className="fl-source-inspector-meta">
        {onlineItem.kind && <span>{onlineItem.kind === "fact_check" ? "Published fact check" : "Coverage"}</span>}
        {onlineItem.publisher && <span>Publisher: {onlineItem.publisher}</span>}
        {onlineItem.date && <span>Published: {String(onlineItem.date).slice(0, 10)}</span>}
        {onlineItem.rating && <span>Rating: {onlineItem.rating}</span>}
        {url && <a href={url} target="_blank" rel="noopener noreferrer"><ExternalLink aria-hidden="true" />Open source</a>}
      </div>}
      {source.recordId && <p className="fl-source-inspector-record"><b>Record identifier</b>{source.recordId}</p>}
      {source.contextual && description && <p className="fl-source-inspector-excerpt">{description}</p>}
      <div className="fl-source-inspector-claims">
        {source.records.map(({ claim, index, evidence, item }) => <article key={`${source.id}-${index}`}>
          <div><b>CLAIM {String(index + 1).padStart(2, "0")}</b><span className={`tone-${claim.verdict === "Supported" ? "supported" : claim.verdict === "Refuted" ? "refuted" : "unclear"}`}>{claim.status === "Opinion" ? "Opinion" : claim.status === "Non-Checkable" ? "Not checkable" : claim.verdict || "Not enough evidence"}</span></div>
          <p className="fl-source-inspector-claim" dir="auto">{claim.text}</p>
          {!source.contextual && evidence && <><span className="fl-source-inspector-label">PASSAGE USED FOR THIS CLAIM</span><blockquote dir="auto">{evidence}</blockquote></>}
          {source.contextual && item?.rating && <p className="fl-source-inspector-note">Published rating shown as external context. Check its wording and scope before treating it as a direct match.</p>}
        </article>)}
      </div>
      {source.contextual && <p className="fl-source-inspector-note">Online context is separate from local evidence. A headline alone does not determine the verdict.</p>}
    </aside>
  );
}

function ReportFeedback({ value, onSubmit }) {
  const [rating, setRating] = useState(value?.rating || "");
  const [note, setNote] = useState(value?.note || "");
  const [saved, setSaved] = useState(() => !!value?.submittedAt);
  const submit = (event) => {
    event.preventDefault();
    if (!rating) return;
    onSubmit({ rating, note: note.trim(), submittedAt: new Date().toISOString() });
    setSaved(true);
  };

  return (
    <form className="fl-report-feedback" onSubmit={submit}>
      <div className="fl-report-feedback-head">
        <div><span className="fl-report-feedback-kicker">REPORT REVIEW</span><h3>Was this result useful?</h3><p>Your feedback is saved with this case on this browser. It does not change the verdict.</p></div>
        {saved && <span className="fl-report-feedback-confirm"><Check /> Saved</span>}
      </div>
      <div className="fl-report-feedback-actions">
        <button type="button" className={rating === "helpful" ? "is-selected" : ""} aria-pressed={rating === "helpful"} onClick={() => { setRating("helpful"); setSaved(false); }}><Check /> Helpful</button>
        <button type="button" className={rating === "incorrect" ? "is-selected is-incorrect" : ""} aria-pressed={rating === "incorrect"} onClick={() => { setRating("incorrect"); setSaved(false); }}><X /> I think this is incorrect</button>
      </div>
      <label htmlFor="fl-report-feedback-note">Optional note</label>
      <textarea id="fl-report-feedback-note" value={note} onChange={(event) => { setNote(event.target.value); setSaved(false); }} maxLength={1200} placeholder="What should we review?" />
      <div className="fl-report-feedback-footer"><span>{note.length}/1200</span><button type="submit" disabled={!rating}><Check /> Save feedback</button></div>
    </form>
  );
}

function FactCheckReport({ data, originalText, onCopied, isLiveBackend, onReviewFeedback }) {
  const scoreRef = useRef(null);
  const [scoreVisible, setScoreVisible] = useState(false);

  useEffect(() => {
    const scoreNode = scoreRef.current;
    if (!scoreNode) return undefined;
    if (!("IntersectionObserver" in window)) {
      const fallbackFrame = window.requestAnimationFrame(() => setScoreVisible(true));
      return () => window.cancelAnimationFrame(fallbackFrame);
    }

    const observer = new IntersectionObserver(([entry]) => {
      setScoreVisible(entry.isIntersecting);
    }, { threshold: 0.12 });
    observer.observe(scoreNode);
    return () => observer.disconnect();
  }, [data.overallConfidence, data.subClaims.length]);

  if (!data.subClaims.length) {
    return (
      <div className="fl-fade-up p-10 text-center rounded-2xl" style={{ border: `2px dashed ${C.lineStrong}`, backgroundColor: C.paperRaised }}>
        <FileText className="w-5 h-5 mx-auto mb-2" style={{ color: C.inkFaint }} />
        <p className="text-sm" style={{ color: C.inkSoft, fontFamily: BODY }}>No checkable factual claims were found in this text.</p>
      </div>
    );
  }

  const isUrdu = data.language === "ur";
  const gaugeColor = VERDICT_TEXT_COLOR[data.overallVerdict] || C.inkFaint;
  const saveAsPdf = () => {
    const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" })[character]);
    const generatedAt = new Intl.DateTimeFormat("en-PK", { dateStyle: "long", timeStyle: "medium", timeZone: "Asia/Karachi" }).format(new Date());
    const printWindow = window.open("", "_blank", "width=960,height=760");
    if (!printWindow) {
      onCopied("Allow popups to create the PDF case file");
      return;
    }
    const verdict = escapeHtml(data.overallVerdict || "Reviewed");
    const claimsHtml = data.subClaims.map((claim, index) => {
      const isOpinion = claim.status === "Opinion";
      const isNotCheckable = claim.status === "Non-Checkable";
      const tone = claim.verdict === "Supported" ? "#18724f" : claim.verdict === "Refuted" ? "#b83249" : "#896817";
      const status = isOpinion ? "Opinion" : isNotCheckable ? "Not checkable" : claim.verdict || "Not enough evidence";
      const evidence = claim.evidence || "No decision passage was returned for this claim.";
      const conflicts = (claim.evidenceConflicts || []).filter((item) => item?.evidence && ["Supported", "Refuted"].includes(item.verdict));
      const conflictSides = ["Supported", "Refuted"].includes(claim.verdict)
        ? [{ verdict: claim.verdict, evidence: claim.evidence, source_title: claim.sourceTitle, source: claim.source, source_id: claim.sourceId }, ...conflicts]
        : ["Supported", "Refuted"].map((itemVerdict) => conflicts.find((item) => item.verdict === itemVerdict)).filter(Boolean);
      const disagreement = conflictSides.some((item) => item.verdict === "Supported") && conflictSides.some((item) => item.verdict === "Refuted") ? `<section class="disagreement" style="margin-top:14px;padding:14px;border:1.5px solid #c9b978;border-radius:12px;background:#fff9e8"><span class="label" style="color:#80631a">CONFLICTING RETRIEVED EVIDENCE</span><p style="color:#574b2e">These passages received opposing model verdicts. Compare their wording and sources. The main verdict above remains the analyzer’s overall assessment.</p><div class="disagreement-grid" style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px">${conflictSides.map((item) => `<article class="disagreement-side ${item.verdict === "Supported" ? "support" : "refute"}" style="padding:12px;border:1px solid ${item.verdict === "Supported" ? "#b6d9c2" : "#e4c1c4"};border-top:3px solid ${item.verdict === "Supported" ? "#18724f" : "#b83249"};border-radius:9px;background:#fff"><b style="color:${item.verdict === "Supported" ? "#176343" : "#a23542"}">${escapeHtml(item.verdict === "Supported" ? "Supports the claim" : "Contradicts the claim")}</b><p dir="auto" style="color:#24382d">${escapeHtml(item.evidence || "")}</p><small style="color:#65766c">${escapeHtml(item.source_title || item.source || "Evidence corpus")}${item.source_id ? ` · Record ${escapeHtml(item.source_id)}` : ""}</small></article>`).join("")}</div></section>` : "";
      const onlineItems = (claim.onlineEvidence || []).map((item) => `<li><b>${escapeHtml(item.kind === "fact_check" ? "Fact check" : "Coverage")}</b><span>${escapeHtml(item.title || "Online source")}</span>${item.publisher ? `<small>${escapeHtml(item.publisher)}</small>` : ""}${item.rating ? `<small>Rating: ${escapeHtml(item.rating)}</small>` : ""}${item.url ? `<small>${escapeHtml(item.url)}</small>` : ""}</li>`).join("");
      const onlineSection = claim.onlineChecked ? `<section class="online"><span class="label">ONLINE RETRIEVAL</span>${onlineItems ? `<ul>${onlineItems}</ul>` : `<p>${escapeHtml(claim.onlineErrors?.join(" · ") || "Checked, no online context was returned.")}</p>`}</section>` : "";
      const metrics = [
        claim.confidence != null ? `<span><b>Model confidence</b>${escapeHtml(claim.confidence)}%</span>` : "",
        claim.embeddingScore != null ? `<span><b>Semantic match</b>${Number(claim.embeddingScore).toFixed(4)}</span>` : "",
        claim.bm25Score != null ? `<span><b>Keyword retrieval</b>${Number(claim.bm25Score).toFixed(4)}</span>` : "",
      ].filter(Boolean).join("");
      return `<article class="claim" style="--tone:${tone}"><div class="claim-head"><span class="number">CLAIM ${String(index + 1).padStart(2, "0")}</span><span class="status">${escapeHtml(status)}</span></div><h2 dir="auto">${escapeHtml(claim.text)}</h2>${claim.sourceText ? `<p class="detail"><b>Original sentence</b>${escapeHtml(claim.sourceText)}</p>` : ""}${claim.resolvedText && claim.resolvedText !== claim.text ? `<p class="detail"><b>Resolved reading</b>${escapeHtml(claim.resolvedText)}</p>` : ""}${claim.textEn && claim.textEn !== claim.text ? `<p class="translation"><b>English reading</b>${escapeHtml(claim.textEn)}</p>` : ""}${claim.note ? `<p class="detail"><b>Review note</b>${escapeHtml(claim.note)}</p>` : ""}<div class="evidence"><span class="label">${isOpinion || isNotCheckable ? "REVIEW NOTE" : "RETRIEVED EVIDENCE"}</span><p dir="auto">${escapeHtml(evidence)}</p><div class="source"><b>Evidence source</b><span>${escapeHtml(claim.sourceTitle || claim.source || "Evidence corpus")}</span>${claim.sourceId ? `<b>Record identifier</b><span>${escapeHtml(claim.sourceId)}</span>` : ""}</div></div>${disagreement}${claim.reason ? `<p class="detail rationale"><b>Verdict rationale</b>${escapeHtml(claim.reason)}</p>` : ""}${metrics ? `<div class="metrics">${metrics}</div>` : ""}${onlineSection}</article>`;
    }).join("");
    const countStatus = (status) => data.subClaims.filter((claim) => claim.status === status).length;
    const supportedCount = data.subClaims.filter((claim) => claim.verdict === "Supported").length;
    const refutedCount = data.subClaims.filter((claim) => claim.verdict === "Refuted").length;
    const inconclusiveCount = data.subClaims.filter((claim) => claim.status === "Fact" && !["Supported", "Refuted"].includes(claim.verdict)).length;
    const reportHtml = `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>FactLens Case File</title><style>
      @page{size:auto;margin:15mm}*{box-sizing:border-box}body{margin:0;background:#eef3ef;color:#17251d;font:15px/1.65 Arial,"Noto Nastaliq Urdu",sans-serif;text-align:justify;text-justify:inter-word}.sheet{max-width:940px;margin:28px auto;padding:40px;background:#fff;border:2px solid #b9cfc0;border-radius:22px;box-shadow:0 14px 40px #173b2818}.brand{display:flex;justify-content:space-between;align-items:center;padding-bottom:18px;border-bottom:2px solid #dce5de;color:#245b40;font-size:12px;font-weight:800;letter-spacing:.12em;text-transform:uppercase}.brand span:last-child{color:#718077;font-weight:600;letter-spacing:.04em}.eyebrow{margin:26px 0 6px;color:#357451;font-size:11px;font-weight:800;letter-spacing:.14em;text-transform:uppercase}h1{margin:0;font-size:38px;line-height:1.08;letter-spacing:-.04em;text-align:left}.summary{display:flex;align-items:center;gap:14px;margin:20px 0 12px;padding:17px 20px;border:2px solid #c9d9ce;border-left:7px solid ${escapeHtml(gaugeColor)};border-radius:14px;background:linear-gradient(105deg,#edf7f0,#f5f7ed 58%,#edf3f8)}.summary strong{color:${escapeHtml(gaugeColor)};font-size:21px;text-align:left}.summary span{color:#53655a}.meta-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;margin:12px 0 22px}.meta{padding:10px 12px;border:1px solid #ccd9e3;border-radius:10px;background:#f1f6fa;color:#344f66;font-size:12px}.meta:nth-child(2){border-color:#e5d7ae;background:#fcf7e9;color:#6d5723}.meta:nth-child(3){border-color:#c7ddd0;background:#eff7f1;color:#2f6548}.meta:nth-child(4){border-color:#e6c9c4;background:#fbf1ef;color:#854b42}.meta b{display:block;margin-bottom:3px;font-size:10px;letter-spacing:.08em;text-transform:uppercase}.stats{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:26px}.stats span{padding:6px 10px;border:1px solid #d1ded5;border-radius:8px;background:#f6f9f6;color:#405348;font-size:12px}.stats .good{border-color:#b6d9c2;background:#edf8f0;color:#176343}.stats .bad{border-color:#e4c1c4;background:#fff1f1;color:#a23542}.stats .unclear{border-color:#e8d7a8;background:#fff9e8;color:#80631a}.original{padding:20px;margin:20px 0 28px;border:1px solid #cbd8e0;border-left:5px solid #5781a0;border-radius:14px;background:#f1f6fa}.label{display:block;color:#647d8d;font-size:10px;font-weight:800;letter-spacing:.12em;text-align:left}.original p{margin:8px 0 0;font-size:17px;white-space:pre-wrap;overflow-wrap:anywhere}.claim{break-inside:avoid;margin:16px 0;padding:20px;border:1.5px solid #cbd8d0;border-top:4px solid var(--tone);border-radius:15px;background:linear-gradient(140deg,#fff 65%,#f5f8f5)}.claim-head{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #e2e9e4;padding-bottom:10px}.number{color:#718077;font-size:12px;font-weight:800;letter-spacing:.08em;text-align:left}.status{padding:5px 10px;border:1px solid var(--tone);border-radius:999px;background:#fff;color:var(--tone);font-size:12px;font-weight:800;text-align:center}.claim h2{margin:15px 0;font-size:20px;line-height:1.5;overflow-wrap:anywhere}.detail{margin:10px 0;padding:10px 12px;border:1px solid #d5e2e8;border-radius:9px;background:#f5f9fb;color:#354d5b;white-space:pre-wrap;overflow-wrap:anywhere}.detail b{display:block;margin-bottom:3px;color:#527083;font-size:10px;letter-spacing:.08em;text-align:left;text-transform:uppercase}.rationale{border-color:#e6ddb9;background:#fbf8ed;color:#63562d}.rationale b{color:#826c2d}.translation{margin:10px 0;padding:10px 12px;border:1px solid #c8dce1;border-radius:9px;background:#f0f7f8;color:#365a60}.evidence{padding:15px;border:1px solid #c8ddcf;border-radius:11px;background:#f0f7f1}.evidence p{margin:6px 0 13px;white-space:pre-wrap;overflow-wrap:anywhere}.source{display:flex;flex-wrap:wrap;gap:6px 10px;padding-top:10px;border-top:1px solid #cbdccf;color:#43594a;font-size:12px}.source b{color:#26392e}.metrics{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}.metrics span{padding:8px 11px;border:1px solid #c8d5e5;border-radius:9px;background:#f0f5fb;color:#345575;font-size:12px}.metrics b{display:block;margin-bottom:2px;color:#54769a;font-size:9px;letter-spacing:.08em;text-transform:uppercase}.online{margin-top:12px;padding:13px;border:1px solid #ead9ad;border-radius:11px;background:#fff9e9}.online .label{color:#806a2e}.online ul{display:grid;gap:7px;margin:9px 0 0;padding:0;list-style:none}.online li{padding:9px;border:1px solid #eee1c3;border-radius:8px;background:#fffdf7;color:#574b2e;overflow-wrap:anywhere}.online li b{display:inline-block;margin-right:8px;color:#815e19}.online li span,.online li small{display:block}.online li small{margin-top:3px;color:#796d4e}.caveat{margin-top:24px;padding:14px 16px;border:1.5px solid #b9cde0;border-left:5px solid #5c7fa0;border-radius:11px;background:#f0f5fa;color:#43596d;font-size:12px}.footer{margin-top:24px;padding-top:14px;border-top:2px solid #cbd8d0;color:#65766c;font-size:11px;text-align:center}.section-title{display:flex;justify-content:space-between;align-items:end;margin:25px 0 8px;padding-bottom:8px;border-bottom:1px solid #cbd8d0}.section-title span{color:#647d8d;font-size:11px;font-weight:800;letter-spacing:.1em}.section-title b{color:#617065;font-size:12px}@media(max-width:650px){.sheet{margin:0;padding:22px;border-radius:0}.meta-grid{grid-template-columns:repeat(2,minmax(0,1fr))}h1{font-size:31px}}@media print{*{-webkit-print-color-adjust:exact!important;print-color-adjust:exact!important}body{background:#fff}.sheet{max-width:none;margin:0;padding:0;border:0;border-radius:0;box-shadow:none}.claim{page-break-inside:avoid}.meta-grid{grid-template-columns:repeat(4,minmax(0,1fr))}}
      </style></head><body><main class="sheet"><header class="brand"><span>◉ FactLens</span><span>Bilingual verification case file</span></header><p class="eyebrow">Verified case file</p><h1>${data.allOpinion ? "A claim needs context" : "Evidence and verdict"}</h1><section class="summary"><strong>${verdict}${data.overallVerdictUr ? ` · ${escapeHtml(data.overallVerdictUr)}` : ""}</strong><span>${data.overallConfidence == null ? "Confidence not reported" : `${escapeHtml(data.overallConfidence)}% model confidence`} · ${data.subClaims.length} claims reviewed</span></section><section class="meta-grid"><div class="meta"><b>Generated at</b>${escapeHtml(generatedAt)} PKT</div><div class="meta"><b>Analysis mode</b>${escapeHtml(data.mode || "Preview")}</div><div class="meta"><b>Input language</b>${isUrdu ? "Urdu" : "English"}</div><div class="meta"><b>Analysis time</b>${data.analysisTimeMs == null ? "Not reported" : `${escapeHtml(data.analysisTimeMs)} ms`}</div></section><div class="stats"><span class="good">${supportedCount} supported</span><span class="bad">${refutedCount} refuted</span><span class="unclear">${inconclusiveCount} inconclusive</span><span>${countStatus("Opinion")} opinion</span><span>${countStatus("Non-Checkable")} not checkable</span></div><section class="original"><span class="label">ORIGINAL TEXT</span><p dir="auto">${escapeHtml(originalText)}</p>${data.originalTextEn ? `<p dir="auto"><b>English reading</b> ${escapeHtml(data.originalTextEn)}</p>` : ""}</section><div class="section-title"><span>CLAIM BY CLAIM REVIEW</span><b>${data.subClaims.length} entries</b></div>${claimsHtml}<p class="caveat"><b>How to read confidence:</b> Model confidence describes the model’s assessment. It is not the probability that a claim is true. Evidence matching scores measure retrieval relevance, not source reliability. In enhanced mode a clear published rating can change the verdict; two independent, strongly aligned GDELT headlines can create a provisional signal. Article text is not fetched, so review the linked publisher pages.</p><footer class="footer">FactLens · Generated ${escapeHtml(generatedAt)} PKT · ${escapeHtml(data.decompositionMethod || "Standard claim extraction")}${data.usedRetry ? " · bounded retry performed" : ""}${data.usedWikipediaFallback ? " · Wikipedia context used" : ""}</footer></main><script>window.addEventListener("load",()=>setTimeout(()=>window.print(),250));</script></body></html>`;
    printWindow.document.open();
    printWindow.document.write(reportHtml);
    printWindow.document.close();
    onCopied("Print dialog opened. Choose Save as PDF");
  };
  const reportText = () => {
    const lines = [
      `FactLens fact check report`,
      `Text: "${originalText}"`,
      data.originalTextEn ? `English Translation: "${data.originalTextEn}"` : "",
      `Overall: ${data.overallVerdict}${data.overallVerdictUr ? ` (${data.overallVerdictUr})` : ""}${data.overallConfidence != null ? ` (${data.overallConfidence}% confidence)` : ""}`,
      "",
    ].filter(Boolean);
    data.subClaims.forEach((c, i) => {
      lines.push(`${i + 1}. ${c.text}`);
      if (c.textEn && c.textEn !== c.text) lines.push(`   [EN]: ${c.textEn}`);
      if (c.status === "Opinion") {
        lines.push(`   Opinion, not fact checked (${c.reason || "subjective statement"})`);
      } else if (c.status === "Non-Checkable") {
        lines.push(`   Not Checkable, ${c.reason || "not a checkable factual claim"}`);
      } else {
        lines.push(`   ${c.verdict}${c.verdictUr ? ` (${c.verdictUr})` : ""} (${c.confidence}%) - ${c.evidence}`);
      }
    });
    return lines.join("\n");
  };

  return (
    <div className="flex flex-col gap-4">
      <section className="fl-result-signal fl-fade-up" aria-label="Verdict overview">
        <div className="fl-result-signal-copy">
          <span className="fl-result-eyebrow"><Sparkles className="w-3.5 h-3.5" /> VERIFIED CASE FILE</span>
          <h2>{data.allOpinion ? "A claim needs context" : "Case file complete"}</h2>
          <p>{data.allOpinion ? "This text does not contain a factual assertion to verify." : "Your result is ready. Open each claim to inspect its evidence and reasoning."}</p>
          <div className="fl-result-metrics">
            <span><b>{data.subClaims.length}</b><small>claims reviewed</small></span>
            <span><b>{data.subClaims.filter((claim) => (claim.evidence || claim.onlineEvidence?.length)).length}</b><small>with evidence</small></span>
            <span><b>{data.overallConfidence == null ? "N A" : `${data.overallConfidence}%`}</b><small>confidence</small></span>
          </div>
        </div>
        <div
          ref={scoreRef}
          className={`fl-result-score${scoreVisible ? " is-visible" : ""}`}
          style={{
            "--result-tone": gaugeColor,
            "--score-target": `${Math.max(0, Math.min(100, Number(data.overallConfidence) || 0)) * 3.6}deg`,
          }}
          role="img"
          aria-label={data.overallConfidence == null ? "Case reviewed, confidence not reported" : `${data.overallConfidence}% model confidence`}
        >
          <div><span>{data.overallConfidence == null ? "FILE" : `${data.overallConfidence}%`}</span><small>{data.overallConfidence == null ? "reviewed" : "confidence"}</small></div>
          <i /><i /><i />
        </div>
        <div className="fl-result-index" aria-hidden="true">FL</div>
      </section>
      <div className="fl-fade-up p-6 rounded-2xl" style={{ border: `2px solid ${C.ink}`, backgroundColor: C.paperRaised, boxShadow: `5px 5px 0 ${C.line}` }}>
        <div className="flex items-start justify-between gap-3 mb-2">
          <Field>Original text</Field>
          <div className="flex items-center gap-2">
            <button type="button" onClick={saveAsPdf} className="fl-icon-btn inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold shrink-0" style={{ color: C.brand, border: `1px solid ${C.line}`, fontFamily: BODY, backgroundColor: C.brandSoft }} title="Opens print settings. Choose Save as PDF to download the case file."><Printer className="w-3.5 h-3.5" />Save as PDF</button>
            <CopyButton getText={reportText} onCopied={onCopied} />
          </div>
        </div>

        {isUrdu && (
          <div className="fl-language-banner">
            <span className="fl-language-banner-mark"><Globe2 /></span>
            <span className="fl-language-banner-title">Urdu detected</span>
            <span className="fl-language-banner-copy" lang="ur" dir="rtl">اردو متن شناخت شدہ۔ ترجمہ اور کثیر النسلی ڈیٹا بیس سے تصدیق فعال ہے</span>
          </div>
        )}

        {hasUrduScript(originalText) && /[A-Za-z]/.test(originalText) ? (
          // mixed urdu / english / roman urdu: one rtl paragraph would scramble the order, so each sentence gets its own direction
          <div className="mb-3 flex flex-col gap-2">
            {originalText.split(/(?<=[.!?۔؟])\s+|\n+/).filter((part) => part.trim()).map((part, index) => (
              <p key={index} className="leading-relaxed" style={{ color: C.ink, fontFamily: BODY, fontSize: "1.05rem" }} dir="auto">{part}</p>
            ))}
          </div>
        ) : (
          <p className="mb-3 leading-relaxed" style={{ color: C.ink, fontFamily: BODY, fontSize: isUrdu ? "1.15rem" : "1rem" }} dir={isUrdu ? "rtl" : "ltr"}>{originalText}</p>
        )}

        {isUrdu && data.originalTextEn && (
          <div className="fl-report-pipeline-reveal mb-5 p-2.5 rounded-lg text-xs flex items-center gap-2" style={{ backgroundColor: C.paperSoft, border: `1px dashed ${C.line}` }}>
            <span className="font-bold text-gray-500 uppercase tracking-wide shrink-0 font-mono">English Pipeline:</span>
            <span className="italic truncate" style={{ color: C.inkSoft, fontFamily: BODY }}>"{data.originalTextEn}"</span>
          </div>
        )}

        {data.allOpinion ? (
          <div className="flex items-start gap-3 p-4 rounded-xl" style={{ backgroundColor: data.subClaims.some((c) => c.status === "Non-Checkable") ? "#FEF9C3" : C.opinionSoft }}>
            {data.subClaims.some((c) => c.status === "Non-Checkable") ? (
              <HelpCircle className="w-5 h-5 shrink-0 mt-0.5" style={{ color: "#854D0E" }} />
            ) : (
              <MessageSquare className="w-5 h-5 shrink-0 mt-0.5" style={{ color: C.opinion }} />
            )}
            <p className="text-sm leading-relaxed font-medium" style={{ color: data.subClaims.some((c) => c.status === "Non-Checkable") ? "#854D0E" : C.opinion, fontFamily: BODY }} dir={isUrdu ? "rtl" : "ltr"}>
              {data.subClaims.some((c) => c.status === "Non-Checkable")
                ? (data.subClaims.find((c) => c.status === "Non-Checkable")?.reason || "Sentence fragment is too brief to form a complete checkable assertion")
                : (data.subClaims.find((c) => c.status === "Opinion")?.reason || "Opinion, not a factual claim, so it will not be checked.")}
            </p>
          </div>
        ) : (
          <div className="fl-report-verdict-reveal flex items-center gap-4 flex-wrap">
            <div className="flex items-center gap-3">
              <VerdictStamp verdict={data.overallVerdict} verdictUr={data.overallVerdictUr} />
            </div>
            {data.usedRetry && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium" style={{ color: C.brand, backgroundColor: C.brandSoft, fontFamily: BODY }}>
                <RefreshCw className="w-3.5 h-3.5" />
                One bounded retry performed
              </span>
            )}
            {data.usedWikipediaFallback && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium" style={{ color: C.info, backgroundColor: C.infoSoft, fontFamily: BODY }}>
                <Globe2 className="w-3.5 h-3.5" />
                Optional Wikipedia fallback used: future flow preview
              </span>
            )}
          </div>
        )}
        {data.subClaims.length > 1 && !data.allOpinion && (
          <div className="mt-3 pt-3 flex items-center gap-2 flex-wrap text-xs" style={{ borderTop: `1.5px dashed ${C.line}`, color: C.inkSoft, fontFamily: BODY }}>
            <span className="font-bold">Decomposition Summary:</span>
            <span className="inline-flex items-center gap-1 font-semibold" style={{ color: C.supported }}>
              <CheckCircle2 className="w-3 h-3" />
              {data.subClaims.filter((c) => c.verdict === "Supported").length} Supported
            </span>
            <span>•</span>
            <span className="inline-flex items-center gap-1 font-semibold" style={{ color: C.refuted }}>
              <XCircle className="w-3 h-3" />
              {data.subClaims.filter((c) => c.verdict === "Refuted").length} Refuted
            </span>
            {data.subClaims.some((c) => c.verdict === "Not Enough Evidence") && (
              <>
                <span>•</span>
                <span className="inline-flex items-center gap-1 font-semibold" style={{ color: "#8A6A00" }}>
                  <HelpCircle className="w-3 h-3" />
                  {data.subClaims.filter((c) => c.verdict === "Not Enough Evidence").length} Inconclusive
                </span>
              </>
            )}
          </div>
        )}
        {isLiveBackend && (
          <div className="fl-report-engine-reveal mt-3 pt-3 flex items-center gap-2 flex-wrap" style={{ borderTop: `1.5px dashed ${C.line}` }}>
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-sm font-bold" style={{ color: "#065F46", backgroundColor: "#D1FAE5", border: "1.5px solid #10B981", fontFamily: MONO }}>
              <Sparkles className="w-3.5 h-3.5" />
              LIVE PYTHON ENGINE (spaCy + BM25)
            </span>
            {data.mode && (
              <span className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-full text-sm font-bold" style={{ color: data.mode === "enhanced" ? C.info : C.inkSoft, backgroundColor: data.mode === "enhanced" ? C.infoSoft : C.paperSoft, border: `1px solid ${data.mode === "enhanced" ? tint(C.info, 30) : C.line}`, fontFamily: MONO }}>
                <Globe2 className="w-3.5 h-3.5" />
                {data.mode === "enhanced" ? "ENHANCED MODE" : "BASELINE MODE"}
              </span>
            )}
            {data.analysisTimeMs != null && (
              <span className="text-xs font-mono" style={{ color: C.inkFaint }}>analysis {data.analysisTimeMs} ms</span>
            )}
            {data.usedOnlineRetrieval && data.onlineServices.length > 0 && (
              <span className="text-xs font-mono" style={{ color: C.info }}>online: {data.onlineServices.join(" + ")}</span>
            )}
          </div>
        )}
        {isLiveBackend && data.usedOnlineRetrieval && data.onlineErrors.length > 0 && (
          <ul className="mt-2 flex flex-col gap-1">
            {data.onlineErrors.map((error, i) => (
              <li key={i} className="text-[11px]" style={{ color: C.warn, fontFamily: BODY }}>{formatOnlineError(error)}</li>
            ))}
          </ul>
        )}
      </div>

      <EvidenceNetwork claims={data.subClaims} />

      {data.corefResolutions.length > 0 && (
        <Disclosure icon={Link2} title="Context resolution" subtitle={`${data.corefResolutions.length} reference${data.corefResolutions.length > 1 ? "s" : ""} resolved automatically`} accent={C.info}>
          <p className="text-xs mb-3" style={{ color: C.inkFaint, fontFamily: BODY }}>Before analyzing the text, FactLens automatically figures out what each pronoun refers to. This happens on its own, so the user never resolves anything manually.</p>
          <div className="flex flex-col gap-2">
            {data.corefResolutions.map((c, i) => (
              <div key={i} className="flex items-center gap-2 text-sm flex-wrap" style={{ fontFamily: BODY }}>
                <span className="px-2 py-0.5 rounded-md font-semibold" style={{ backgroundColor: C.highlightSoft, color: C.ink }}>{c.from}</span>
                <ArrowRight className="w-3.5 h-3.5" style={{ color: C.inkFaint }} />
                <span className="px-2 py-0.5 rounded-md font-semibold" style={{ backgroundColor: C.supportedSoft, color: C.ink }}>{c.to}</span>
              </div>
            ))}
          </div>
        </Disclosure>
      )}

      <Disclosure icon={FileText} title="Claim breakdown" subtitle={`${data.decompositionMethod === "llm" ? "Model based claim extraction" : "Rule based baseline decomposition"} • ${data.subClaims.length} sub claim${data.subClaims.length > 1 ? "s" : ""}`} defaultOpen>
        <p className="text-xs mb-3" style={{ color: C.inkFaint, fontFamily: BODY }}>
          {data.decompositionMethod === "llm"
            ? "FactLens extracts each factual claim as a standalone sentence with a language model (Qwen 2.5 3B Instruct): reported claims without who said them, references resolved, questions left out."
            : "FactLens decomposes complex sentences into atomic, independently verifiable claims using spaCy dependency parse rules (Iteration 1 baseline)."}
        </p>
        <ClaimExplorer claims={data.subClaims} />
      </Disclosure>

      <Disclosure icon={Settings2} title="Technical details" subtitle="Retrieval, ranking, and verification internals">
        <TechDetails data={data} />
      </Disclosure>
      <ReportFeedback key={data.reviewFeedback?.submittedAt || `new-${originalText}`} value={data.reviewFeedback} onSubmit={onReviewFeedback} />
    </div>
  );
}

const HATE_DONE = [
  ["Datasets cleaned into one schema", "HateXplain (19,192 English rows), HateCheck (3,728 English test cases) and a clean Urdu set (7,770 rows) now share the same columns: text, label, target, language, source, split."],
  ["Train, validation and test splits ready", "HateXplain and the Urdu set are split for training. HateCheck is kept for testing only and is never trained on."],
  ["Data tools written", "Scripts to prepare the data, find exact and near duplicate texts, add English and Urdu labels, and review machine translations. The original text is never changed."],
  ["Result format fixed in the API", "The backend already returns classification, target, cues and reason, so the trained model can replace the placeholder without changing the interface."],
];

const HATE_NEXT = [
  ["Remove duplicate leakage", "Run the near duplicate check on every file and fix duplicates that carry different labels, so test data does not leak into training."],
  ["Check the Urdu data", "A native Urdu speaker reviews the target group terms and a sample of translations. Machine translations are not used for evaluation unchecked."],
  ["Add Roman Urdu data", "Prepare RUHSOLD so Roman Urdu text is classified directly instead of only being converted to English."],
  ["Train the classifier", "Fine tune a multilingual transformer on HateXplain and the Urdu set. Report macro F1 per label and per language."],
  ["Test with HateCheck", "Find weak cases such as negation, quoted slurs and neutral group mentions, then fix them."],
  ["Target group and cue words", "Name the targeted group and highlight the words that drove the decision."],
  ["Connect to the case file", "Replace the keyword placeholder with the model, run it per sentence, and show the result in this tab, with tests and a short report section."],
];

function HateStepList({ items, done }) {
  return (
    <ul className="flex flex-col gap-3">
      {items.map(([title, body], i) => (
        <li key={title} className="flex items-start gap-3">
          <span
            className="mt-0.5 w-6 h-6 shrink-0 rounded-full flex items-center justify-center text-[11px] font-bold"
            style={done
              ? { backgroundColor: "#DCFCE7", color: "#166534", border: "1.5px solid #86EFAC" }
              : { backgroundColor: "#FEF3C7", color: "#B45309", border: "1.5px solid #FCD34D", fontFamily: MONO }}
          >
            {done ? <Check className="w-3.5 h-3.5" strokeWidth={3} /> : i + 1}
          </span>
          <span className="text-sm leading-relaxed" style={{ color: C.inkSoft, fontFamily: BODY }}>
            <strong>{title}.</strong> {body}
          </span>
        </li>
      ))}
    </ul>
  );
}

function HateSpeechReport({ originalText, analysis }) {
  const cues = Array.isArray(analysis?.cues) ? analysis.cues.filter((cue) => typeof cue === "string" && cue.trim()) : [];
  const [selectedCue, setSelectedCue] = useState(0);
  const lowerText = (originalText || "").toLocaleLowerCase();
  const cueMatches = [];
  cues.forEach((cue, cueIndex) => {
    const needle = cue.toLocaleLowerCase();
    let fromIndex = 0;
    while (needle && fromIndex < lowerText.length) {
      const start = lowerText.indexOf(needle, fromIndex);
      if (start < 0) break;
      cueMatches.push({ start, end: start + cue.length, cueIndex, cue });
      fromIndex = start + needle.length;
    }
  });
  cueMatches.sort((a, b) => a.start - b.start || (b.end - b.start) - (a.end - a.start));
  const visibleMatches = [];
  let endOfLast = 0;
  cueMatches.forEach((match) => {
    if (match.start >= endOfLast) {
      visibleMatches.push(match);
      endOfLast = match.end;
    }
  });
  const textParts = [];
  let textCursor = 0;
  visibleMatches.forEach((match) => {
    if (match.start > textCursor) textParts.push({ text: originalText.slice(textCursor, match.start), key: `plain-${textCursor}` });
    textParts.push({ text: originalText.slice(match.start, match.end), match, key: `cue-${match.start}-${match.cueIndex}` });
    textCursor = match.end;
  });
  if (textCursor < (originalText || "").length) textParts.push({ text: originalText.slice(textCursor), key: `plain-${textCursor}` });
  const activeCue = cues[selectedCue];
  const selectedCueIsInText = visibleMatches.some((match) => match.cueIndex === selectedCue);
  const classification = analysis?.classification || "No preview available";
  const tone = classification === "Hate" ? C.warn : classification === "Offensive" ? C.mixed : C.supported;
  return (
    <div className="fl-hate-map-card fl-fade-up">
      <div className="fl-hate-map-heading">
        <div>
          <span className="fl-hate-kicker"><Sparkles className="w-3.5 h-3.5" /> LANGUAGE CONTEXT MAP</span>
          <h3>See what drew attention</h3>
          <p>Select a highlighted phrase to inspect the returned cue and surrounding explanation.</p>
        </div>
        <span className="fl-hate-preview-label"><AlertTriangle className="w-3.5 h-3.5" /> Experimental preview</span>
      </div>

      <div className="fl-hate-caution"><AlertTriangle className="w-4 h-4" /><p><b>Prototype output</b> The current backend uses a simple keyword check, not a trained classifier. Cues can miss context or flag harmless wording. Treat this as an interface preview, not a reliable assessment.</p></div>

      <div className="fl-hate-result-strip">
        <div><span>PROTOTYPE LABEL</span><b style={{ color: tone }}>{classification}</b></div>
        <div><span>LIKELY TARGET</span><b>{analysis?.target || "Not identified"}</b></div>
        <div><span>PHRASES TO REVIEW</span><b>{cues.length}</b></div>
      </div>

      <div className="fl-hate-map-layout">
        <section className="fl-hate-text-panel">
          <div className="fl-hate-panel-label"><FileText className="w-4 h-4" /> Submitted text</div>
          <p className="fl-hate-annotated-text" dir="auto">
            {textParts.length ? textParts.map((part) => part.match ? (
              <button key={part.key} type="button" aria-pressed={selectedCue === part.match.cueIndex} onClick={() => setSelectedCue(part.match.cueIndex)} className={`fl-hate-highlight tone-${part.match.cueIndex % 4}${selectedCue === part.match.cueIndex ? " is-selected" : ""}`}>{part.text}<span>{part.match.cueIndex + 1}</span></button>
            ) : <span key={part.key}>{part.text}</span>) : <span>{originalText || "No input text was saved for this analysis."}</span>}
          </p>
          <div className="fl-hate-legend"><span><i /> Returned cue phrase</span><small>{visibleMatches.length} highlighted occurrence{visibleMatches.length === 1 ? "" : "s"}</small></div>
        </section>

        <aside className="fl-hate-cue-panel">
          {activeCue ? (
            <>
              <div className="fl-hate-cue-top"><span className={`fl-hate-cue-number tone-${selectedCue % 4}`}>0{selectedCue + 1}</span><span>RETURNED CUE</span></div>
              <h4>{activeCue}</h4>
              {!selectedCueIsInText && <p className="fl-hate-unmatched-note">This returned phrase was not found as an exact match in the submitted text.</p>}
              <p className="fl-hate-cue-explanation">{analysis?.reason || "The prototype did not return a context explanation."}</p>
              <div className="fl-hate-target-card"><ShieldCheck className="w-4 h-4" /><span><small>Likely target</small><b>{analysis?.target || "Not identified"}</b></span></div>
              <p className="fl-hate-context-note">A phrase alone does not establish harmful intent. Review the full statement and situation before drawing conclusions.</p>
              <div className="fl-hate-cue-list" aria-label="Returned cue phrases">
                {cues.map((cue, index) => <button type="button" key={`${cue}-${index}`} onClick={() => setSelectedCue(index)} className={selectedCue === index ? "is-active" : ""}><span>{String(index + 1).padStart(2, "0")}</span>{cue}<ChevronRight className="w-3.5 h-3.5" /></button>)}
              </div>
            </>
          ) : (
            <div className="fl-hate-empty-cues"><span className="fl-hate-empty-face"><LensMascot mood="unsure" size={66} bowtie={false} /></span><h4>No cue phrases returned</h4><p>{classification === "Normal" ? "The current prototype returned no phrases to highlight. This does not guarantee that the text is harmless." : "The current prototype returned a label without phrase highlights."}</p></div>
          )}
        </aside>
      </div>

      <details className="fl-hate-project-details">
        <summary>Module progress and limitations</summary>
        <p>The hate speech module is still being developed. Dataset preparation is underway and the trained classifier is planned for a later project iteration.</p>
        <HateStepList items={HATE_DONE} done />
        <HateStepList items={HATE_NEXT} done={false} />
      </details>
    </div>
  );
}

function ModeComparison({ data, comparison, busy, onCompare }) {
  // only a live backend result reports its mode; mock responses have none
  if (!data.mode) return null;
  const currentMode = data.mode || "baseline";
  const otherMode = currentMode === "enhanced" ? "baseline" : "enhanced";

  const baseClaims = comparison?.baseline?.subClaims || [];
  const enhancedClaims = comparison?.enhanced?.subClaims || [];
  const rowCount = Math.max(baseClaims.length, enhancedClaims.length);
  const changedRows = [];
  for (let i = 0; i < rowCount; i += 1) {
    const base = baseClaims[i];
    const enhanced = enhancedClaims[i];
    if (base && enhanced && base.verdict !== enhanced.verdict) changedRows.push(i);
  }
  const notEnoughIn = (claims) => claims.filter((c) => c.status === "Fact" && c.verdict === "Not Enough Evidence").length;
  const onlineWithContext = enhancedClaims.filter((c) => (c.onlineEvidence || []).length > 0).length;
  const onlineLookupUnavailable = onlineWithContext === 0
    && (comparison?.enhanced?.onlineErrors || []).length > 0;
  const verdictTone = (verdict) => verdict === "Supported" ? C.supported : verdict === "Refuted" ? C.refuted : verdict === "Not Enough Evidence" ? C.warn : C.inkSoft;
  const formatRunTime = (time) => time == null ? "Not reported" : time >= 1000 ? `${(time / 1000).toFixed(2)} sec` : `${time} ms`;

  return (
    <div className="fl-mode-comparison fl-fade-up mb-4 p-5 rounded-2xl" style={{ border: `1.5px solid ${C.lineStrong}`, backgroundColor: C.paperRaised }}>
      <div className="flex items-start justify-between gap-3 flex-wrap mb-2">
        <div>
          <span className="fl-mode-kicker"><RefreshCw /> MODE STUDY</span>
          <p className="text-sm font-bold" style={{ color: C.ink, fontFamily: DISPLAY }}>Compare analysis modes</p>
          <p className="text-xs mt-0.5" style={{ color: C.inkFaint, fontFamily: BODY }}>
            Runs the same text through {currentMode === "enhanced" ? "baseline (local corpora + Wikipedia)" : "enhanced (plus online verification)"} and compares verdicts, evidence sources and measured times.
          </p>
        </div>
        <button
          onClick={onCompare}
          disabled={busy}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold shrink-0"
          style={{ color: C.info, backgroundColor: C.infoSoft, border: `1px solid ${tint(C.info, 30)}`, fontFamily: BODY, opacity: busy ? 0.6 : 1 }}
        >
          {busy ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
          {busy ? `Running ${otherMode} mode…` : `Run ${otherMode} mode`}
        </button>
      </div>

      {comparison?.error && (
        <p className="mt-2 text-xs" style={{ color: C.warn, fontFamily: BODY }}>{comparison.error}</p>
      )}

      {comparison && !comparison.error && (
        <div className="mt-3 flex flex-col gap-3">
          <div className="fl-mode-run-metrics">
            <span><small>BASELINE TIME</small><b>{formatRunTime(comparison.baseline.analysisTimeMs)}</b></span>
            <span><small>ENHANCED TIME</small><b>{formatRunTime(comparison.enhanced.analysisTimeMs)}</b></span>
            {comparison.clientMs != null && <span><small>BROWSER MEASUREMENT</small><b>{formatRunTime(comparison.clientMs)}</b></span>}
          </div>

          <div className="fl-mode-claim-list">
            {Array.from({ length: rowCount }).map((_, i) => {
              const base = baseClaims[i];
              const enhanced = enhancedClaims[i];
              const baseChecked = base?.status === "Fact";
              const enhancedChecked = enhanced?.status === "Fact";
              const baseVerdict = base?.verdict || base?.status || "Unavailable";
              const enhancedVerdict = enhanced?.verdict || enhanced?.status || "Unavailable";
              const onlineTotal = (enhanced?.onlineEvidence || []).length;
              const claimText = enhanced?.text || base?.text || "Claim text unavailable";
              return (
                <article key={i} className="fl-mode-claim-card">
                  <header className="fl-mode-claim-heading">
                    <span>CLAIM {String(i + 1).padStart(2, "0")}</span>
                    <p dir="auto">{claimText}</p>
                    <span className="fl-mode-online-count">{onlineTotal} online item{onlineTotal === 1 ? "" : "s"}</span>
                  </header>
                  <div className="fl-mode-result-pair">
                    {[
                      { label: "Baseline", claim: base, verdict: baseVerdict, checked: baseChecked },
                      { label: "Enhanced", claim: enhanced, verdict: enhancedVerdict, checked: enhancedChecked },
                    ].map((modeResult) => (
                      <section key={modeResult.label} className={`fl-mode-result-card ${modeResult.label.toLowerCase()}`}>
                        <div className="fl-mode-result-top"><span>{modeResult.label}</span><b style={{ color: modeResult.checked ? verdictTone(modeResult.verdict) : C.inkFaint }}>{modeResult.verdict}{modeResult.checked && modeResult.claim?.confidence != null ? ` · ${modeResult.claim.confidence}% confidence` : ""}</b></div>
                        <p dir="auto">{modeResult.checked
                          ? modeResult.verdict === "Not Enough Evidence"
                            ? (modeResult.claim?.reason || "The available evidence did not settle this claim.")
                            : (modeResult.claim?.evidence || "No passage text was returned.")
                          : (modeResult.claim?.reason || "This statement was not checked as a factual claim.")}</p>
                        <small dir="auto">{modeResult.label === "Enhanced" ? "Local evidence source: " : "Source: "}{modeResult.checked
                          ? modeResult.verdict === "Not Enough Evidence"
                            ? (modeResult.claim?.source && !/no relevant|no match|empty/i.test(modeResult.claim.source)
                              ? `Candidate from ${modeResult.claim.source}; not decisive`
                              : "No deciding source")
                            : (modeResult.claim?.source || "Not reported")
                          : "No decision passage used"}</small>
                        {modeResult.label === "Enhanced" && (
                          <div className="fl-mode-online-evidence">
                            <span>ONLINE SOURCES</span>
                            {(modeResult.claim?.onlineEvidence || []).length > 0 ? (
                              <ul>
                                {modeResult.claim.onlineEvidence.slice(0, 3).map((item, itemIndex) => {
                                  const safeUrl = /^https?:\/\//i.test(item.url || "") ? item.url : null;
                                  return (
                                    <li key={item.url || `${item.title}-${itemIndex}`}>
                                      <b>{item.kind === "fact_check" ? "Published fact check" : "Coverage context"}</b>
                                      {item.rating && <em>Rating: {item.rating}</em>}
                                      {safeUrl ? <a href={safeUrl} target="_blank" rel="noreferrer noopener">{item.title || item.publisher || "Open source"}<ExternalLink /></a> : <p>{item.title || "Source title unavailable"}</p>}
                                      {item.publisher && <small>{item.publisher}</small>}
                                    </li>
                                  );
                                })}
                              </ul>
                            ) : (
                              <p>{modeResult.claim?.onlineErrors?.length
                                ? `Online lookup could not complete: ${modeResult.claim.onlineErrors.map(formatOnlineError).join(" · ")}`
                                : modeResult.claim?.onlineChecked
                                  ? "No online source matched this claim in this run."
                                  : "No online lookup completed for this claim."}</p>
                            )}
                          </div>
                        )}
                      </section>
                    ))}
                  </div>
                </article>
              );
            })}
          </div>

          <div className="fl-mode-summary">
            <span className="fl-mode-summary-result">{changedRows.length > 0
              ? `${changedRows.length} verdict${changedRows.length > 1 ? "s" : ""} changed`
              : onlineLookupUnavailable
                ? "Online lookup unavailable; enhanced result stays local"
                : onlineWithContext > 0
                  ? "Online sources reviewed; verdicts unchanged"
                  : "No matching online sources; verdicts unchanged"}</span>
            <span>{notEnoughIn(baseClaims)} inconclusive in baseline</span>
            <span>{notEnoughIn(enhancedClaims)} inconclusive in enhanced</span>
            <span>Online sources for {onlineWithContext} claim{onlineWithContext === 1 ? "" : "s"}</span>
          </div>
          {(comparison.enhanced.onlineErrors || []).length > 0 && (
            <p className="text-xs" style={{ color: C.inkFaint, fontFamily: BODY }}>
              Online step: {comparison.enhanced.onlineErrors.map(formatOnlineError).join(" · ")}
            </p>
          )}
          <p className="fl-mode-caveat">
            Enhanced mode reuses the local analysis and adds online lookups for factual claims. A clear published rating from Google Fact Check Tools can replace a conflicting local verdict. GDELT can change a verdict provisionally only when at least two independent publisher headlines strongly agree with the claim under NLI. GDELT does not fetch article text, so open the linked publishers to review the complete reporting. This comparison shows measured results and timings for this run.
          </p>
        </div>
      )}
    </div>
  );
}

function GuidedReport({ data, originalText, onClose }) {
  const claims = data?.subClaims || [];
  const slides = [
    { kind: "overview" },
    ...claims.flatMap((_, claimIndex) => [
      { kind: "claim", claimIndex },
      { kind: "evidence", claimIndex },
      { kind: "verdict", claimIndex },
    ]),
  ];
  const [step, setStep] = useState(0);
  const current = slides[step];
  const claim = current.claimIndex == null ? null : claims[current.claimIndex];
  const factClaim = claim && (!claim.status || claim.status === "Fact");

  useEffect(() => {
    const priorOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKeyDown = (event) => {
      if (event.key === "Escape") onClose();
      if (event.key === "ArrowRight") setStep((value) => Math.min(slides.length - 1, value + 1));
      if (event.key === "ArrowLeft") setStep((value) => Math.max(0, value - 1));
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = priorOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [onClose, slides.length]);

  const title = current.kind === "overview"
    ? "Case overview"
    : `Claim ${current.claimIndex + 1} of ${claims.length} · ${current.kind === "claim" ? "The statement" : current.kind === "evidence" ? "Source evidence" : "Verdict"}`;

  return createPortal(
    <div className="fl-guided-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="fl-guided-report" role="dialog" aria-modal="true" aria-labelledby="fl-guided-title">
        <header className="fl-guided-header">
          <div>
            <span className="fl-guided-kicker"><Play /> GUIDED CASE WALKTHROUGH</span>
            <h2 id="fl-guided-title">{title}</h2>
          </div>
          <button type="button" className="fl-guided-close" onClick={onClose} aria-label="Close walkthrough"><X /></button>
        </header>
        <div className="fl-guided-progress" aria-label={`Step ${step + 1} of ${slides.length}`}><span style={{ width: `${((step + 1) / slides.length) * 100}%` }} /></div>

        <div className="fl-guided-stage" key={step} aria-live="polite">
          {current.kind === "overview" ? (
            <div className="fl-guided-overview">
              <span className="fl-guided-index">FACTLENS CASE FILE</span>
              <p className="fl-guided-quote" dir="auto">{originalText}</p>
              <div className="fl-guided-outcome">
                <span>OVERALL RESULT</span>
                {data.allOpinion ? <span className="fl-guided-verdict">Context review</span> : <VerdictStamp verdict={data.overallVerdict} verdictUr={data.overallVerdictUr} />}
                <small>{claims.length} statement{claims.length === 1 ? "" : "s"} in this report{data.overallConfidence == null ? "" : ` · ${data.overallConfidence}% confidence`}</small>
              </div>
            </div>
          ) : current.kind === "claim" ? (
            <div className="fl-guided-copy">
              <span className="fl-guided-index">STATEMENT {String(current.claimIndex + 1).padStart(2, "0")}</span>
              <p className="fl-guided-quote" dir="auto">{claim?.text || "No statement text was returned."}</p>
              {claim?.status && claim.status !== "Fact" && <span className="fl-guided-context">{claim.status}</span>}
              {claim?.resolvedText && claim.resolvedText.trim() !== claim.text?.trim() && <p className="fl-guided-note">Context resolved: {claim.resolvedText}</p>}
            </div>
          ) : current.kind === "evidence" ? (
            <div className="fl-guided-copy">
              <span className="fl-guided-index">EVIDENCE RECEIPT</span>
              <blockquote className="fl-guided-evidence">{factClaim ? (claim.evidence || claim.reason || "No supporting passage was returned for this statement.") : (claim?.reason || "This statement was not treated as a factual claim, so evidence retrieval was skipped.")}</blockquote>
              <div className="fl-guided-source-row">
                <span><small>SOURCE</small><b>{factClaim ? (claim.source || "Source not reported") : (claim?.status || "Not applicable")}</b></span>
                {factClaim && claim.confidence != null && <span><small>CONFIDENCE</small><b>{claim.confidence}%</b></span>}
              </div>
            </div>
          ) : (
            <div className="fl-guided-copy fl-guided-verdict-stage">
              <span className="fl-guided-index">ASSESSMENT</span>
              {claim?.status === "Opinion" ? <OpinionPill label={claim.statusUr || "Opinion"} /> : claim?.status === "Non-Checkable" ? <NonCheckablePill label={claim.statusUr || "Not Checkable"} /> : <VerdictStamp verdict={claim?.verdict} verdictUr={claim?.verdictUr} />}
              <p>{claim?.reason || claim?.evidence || "The verdict is based on the retrieved evidence shown in the previous step."}</p>
            </div>
          )}
        </div>

        <footer className="fl-guided-footer">
          <span className="fl-guided-counter">{String(step + 1).padStart(2, "0")} / {String(slides.length).padStart(2, "0")} <small>Use arrow keys to move</small></span>
          <div>
            <button type="button" onClick={() => setStep((value) => Math.max(0, value - 1))} disabled={step === 0} className="fl-guided-secondary"><ArrowLeft /> Back</button>
            {step < slides.length - 1 ? (
              <button type="button" onClick={() => setStep((value) => Math.min(slides.length - 1, value + 1))} className="fl-guided-next">Continue <ChevronRight /></button>
            ) : (
              <button type="button" onClick={onClose} className="fl-guided-next">Finish <CheckCircle2 /></button>
            )}
          </div>
        </footer>
      </section>
    </div>,
    document.body,
  );
}

function SavedCaseInsights({ cases }) {
  const reports = cases.map((item) => ({ item, factCheck: item.results?.factCheck })).filter(({ factCheck }) => factCheck);
  const allClaims = reports.flatMap(({ factCheck }) => factCheck.subClaims || []);
  const factualClaims = allClaims.filter((claim) => claim.status === "Fact");
  const supported = factualClaims.filter((claim) => claim.verdict === "Supported").length;
  const refuted = factualClaims.filter((claim) => claim.verdict === "Refuted").length;
  const evidenceGaps = factualClaims.filter((claim) => claim.verdict !== "Supported" && claim.verdict !== "Refuted").length;
  const totalFactClaims = factualClaims.length;
  const sourceCounts = new Map();
  factualClaims.forEach((claim) => {
    const hasPassage = claim.evidence && !/^no\b/i.test(claim.evidence);
    if (!hasPassage) return;
    const source = claim.sourceTitle || claim.source || "Evidence corpus";
    sourceCounts.set(source, (sourceCounts.get(source) || 0) + 1);
  });
  const rankedSources = [...sourceCounts.entries()].sort((left, right) => right[1] - left[1]);
  const topSources = rankedSources.slice(0, 5);
  const totalSourceUses = rankedSources.reduce((total, [, count]) => total + count, 0);
  const leadingSourceShare = totalSourceUses ? Math.round((rankedSources[0][1] / totalSourceUses) * 100) : 0;
  const concentrationLabel = !totalSourceUses ? "No source data" : rankedSources.length === 1 ? "Single corpus" : leadingSourceShare >= 70 ? "Highly concentrated" : leadingSourceShare >= 45 ? "Some concentration" : "Broad corpus mix";
  const trendCases = [...reports].reverse().slice(-8).map(({ item, factCheck }) => {
    const claims = factCheck.subClaims || [];
    const facts = claims.filter((claim) => claim.status === "Fact");
    return {
      title: item.title || item.originalText || "Saved case",
      date: item.savedAt ? new Date(item.savedAt).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : "Saved",
      supported: facts.filter((claim) => claim.verdict === "Supported").length,
      refuted: facts.filter((claim) => claim.verdict === "Refuted").length,
      inconclusive: facts.filter((claim) => claim.verdict !== "Supported" && claim.verdict !== "Refuted").length,
      total: facts.length,
    };
  });
  const maxTrendCount = Math.max(1, ...trendCases.map((item) => item.total));
  const maxSourceCount = Math.max(1, ...topSources.map(([, count]) => count));
  return (
    <section className="fl-case-insights" aria-label="Insights across saved case files">
      <header className="fl-case-insights-head"><div><span><Sparkles /> SHELF INSIGHTS</span><h3>Your research at a glance</h3><p>Patterns across the {reports.length} saved case {reports.length === 1 ? "file" : "files"} stored on this browser.</p></div><b>{cases.length} / 12</b></header>
      <div className="fl-case-insight-metrics">
        <article className="is-green"><span>Fact claims</span><b>{totalFactClaims}</b><small>across saved reports</small></article>
        <article className="is-blue"><span>Evidence checked</span><b>{supported + refuted}</b><small>supported or refuted</small></article>
        <article className="is-amber"><span>Evidence gaps</span><b>{evidenceGaps}</b><small>still inconclusive</small></article>
        <article className="is-red"><span>Refuted</span><b>{refuted}</b><small>across saved reports</small></article>
      </div>
      <div className="fl-case-insights-grid">
        <section className="fl-case-insight-panel">
          <div className="fl-case-insight-panel-head"><div><span>VERDICT HISTORY</span><h4>Saved checks over time</h4></div><Activity aria-hidden="true" /></div>
          {trendCases.length ? <><div className="fl-case-trend-chart" role="img" aria-label={`Verdict counts for the most recent ${trendCases.length} saved case files`}>
            {trendCases.map((item, index) => <div className="fl-case-trend-column" key={`${item.title}-${index}`} title={`${item.title}: ${item.supported} supported, ${item.refuted} refuted, ${item.inconclusive} inconclusive`}>
              <div className="fl-case-trend-stack" style={{ height: `${Math.max(10, (item.total / maxTrendCount) * 100)}%` }}>
                {item.inconclusive > 0 && <i className="is-inconclusive" style={{ flex: item.inconclusive }} />}
                {item.refuted > 0 && <i className="is-refuted" style={{ flex: item.refuted }} />}
                {item.supported > 0 && <i className="is-supported" style={{ flex: item.supported }} />}
                {!item.total && <i className="is-empty" />}
              </div><small>{item.date}</small>
            </div>)}
          </div><div className="fl-case-trend-legend"><span><i className="is-supported" /> Supported</span><span><i className="is-refuted" /> Refuted</span><span><i className="is-inconclusive" /> Inconclusive</span></div></> : <p className="fl-case-insight-empty">Save a case with factual claims to build a verdict timeline.</p>}
        </section>
        <section className="fl-case-insight-panel">
          <div className="fl-case-insight-panel-head"><div><span>LOCAL EVIDENCE</span><h4>Sources used most often</h4></div><Database aria-hidden="true" /></div>
          {topSources.length ? <ol className="fl-case-source-rank">{topSources.map(([source, count], index) => <li key={source}><div><b>{source}</b><span>{count} {count === 1 ? "claim" : "claims"}</span></div><i><em style={{ width: `${(count / maxSourceCount) * 100}%` }} /></i><small>{String(index + 1).padStart(2, "0")}</small></li>)}</ol> : <p className="fl-case-insight-empty">No retrieved source passages are available in the saved reports yet.</p>}
          <div className="fl-case-diversity">
            <div><span>SOURCE CONCENTRATION</span><b>{concentrationLabel}</b></div>
            {totalSourceUses ? <><div className="fl-case-diversity-track" role="img" aria-label={`${rankedSources.length} corpus labels, top source accounts for ${leadingSourceShare} percent of retrieved passages`}>
              {rankedSources.slice(0, 5).map(([source, count], index) => <i key={source} title={`${source}: ${count} passages`} style={{ width: `${(count / totalSourceUses) * 100}%`, backgroundColor: ["#25835a", "#2876a5", "#c3952a", "#c14954", "#287f7a"][index] }} />)}
              {rankedSources.length > 5 && <i title={`${rankedSources.length - 5} other corpus labels`} style={{ width: `${(rankedSources.slice(5).reduce((total, [, count]) => total + count, 0) / totalSourceUses) * 100}%`, backgroundColor: "#718077" }} />}
            </div><p>{rankedSources.length} corpus {rankedSources.length === 1 ? "label" : "labels"} across {totalSourceUses} retrieved passages. The most used label accounts for {leadingSourceShare}%.</p></> : <p>No source passages are available for comparison.</p>}
          </div>
          <p className="fl-case-source-note">Source counts include passages returned for a factual claim. Online context is not counted as local evidence.</p>
        </section>
      </div>
      <p className="fl-case-insight-footnote"><ShieldCheck /> These summaries describe only the saved reports on this browser. They do not measure truth across a topic or the reliability of a source.</p>
    </section>
  );
}

function CaseTagEditor({ tags = [], onUpdate }) {
  const [draft, setDraft] = useState("");
  const addTag = (event) => {
    event.preventDefault();
    const value = draft.trim().replace(/\s+/g, " ").slice(0, 24);
    if (!value || tags.length >= 6 || tags.some((tag) => tag.toLocaleLowerCase() === value.toLocaleLowerCase())) return;
    onUpdate([...tags, value]);
    setDraft("");
  };
  return <div className="fl-case-tags">
    <div className="fl-case-tag-list"><span>Tags</span>{tags.map((tag) => <span className="fl-case-tag" key={tag}>{tag}<button type="button" onClick={() => onUpdate(tags.filter((item) => item !== tag))} aria-label={`Remove tag ${tag}`} title={`Remove tag ${tag}`}>×</button></span>)}{!tags.length && <small>No tags yet</small>}</div>
    <form onSubmit={addTag}><input aria-label="Add a tag to this case file" value={draft} onChange={(event) => setDraft(event.target.value)} placeholder={tags.length >= 6 ? "Tag limit reached" : "Add a tag"} maxLength={24} disabled={tags.length >= 6} /><button type="submit" disabled={!draft.trim() || tags.length >= 6}>Add</button></form>
  </div>;
}

function SavedCasesDialog({ cases, onClose, onOpen, onDelete, onTogglePin, onUpdateTags, onExport, onImport, currentText, currentResults, onCompare }) {
  const [caseQuery, setCaseQuery] = useState("");
  const [caseVerdict, setCaseVerdict] = useState("all");
  const [caseAge, setCaseAge] = useState("all");
  const [ageCutoffNow, setAgeCutoffNow] = useState(0);
  const [caseTag, setCaseTag] = useState("all");
  const importInputRef = useRef(null);
  useEffect(() => {
    const onKey = (event) => { if (event.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const normalizedQuery = caseQuery.trim().toLocaleLowerCase();
  const availableTags = [...new Set(cases.flatMap((item) => Array.isArray(item.tags) ? item.tags : []))].sort((a, b) => a.localeCompare(b));
  const visibleCases = cases.filter((item) => {
    const factCheck = item.results?.factCheck;
    const claims = factCheck?.subClaims || [];
    const verdictMatch = caseVerdict === "all" || factCheck?.overallVerdict === caseVerdict || claims.some((claim) => claim.verdict === caseVerdict || claim.status === caseVerdict);
    const savedAt = item.savedAt ? new Date(item.savedAt).getTime() : 0;
    const days = caseAge === "all" ? null : Number(caseAge);
    const dateMatch = days == null || (savedAt > 0 && Number.isFinite(savedAt) && savedAt >= ageCutoffNow - days * 24 * 60 * 60 * 1000);
    const tags = Array.isArray(item.tags) ? item.tags : [];
    const tagMatch = caseTag === "all" || tags.includes(caseTag);
    const searchable = [item.title, item.originalText, ...tags, ...claims.flatMap((claim) => [claim.text, claim.textEn, claim.evidence, claim.evidenceEn, claim.source, claim.sourceTitle, claim.reason])].filter(Boolean).join(" ").toLocaleLowerCase();
    return verdictMatch && dateMatch && tagMatch && (!normalizedQuery || searchable.includes(normalizedQuery));
  }).sort((a, b) => Number(!!b.pinned) - Number(!!a.pinned));
  const hasCaseFilters = !!normalizedQuery || caseVerdict !== "all" || caseAge !== "all" || caseTag !== "all";
  const clearCaseFilters = () => { setCaseQuery(""); setCaseVerdict("all"); setCaseAge("all"); setCaseTag("all"); };

  return (
    <div className="fl-cases-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="fl-cases-dialog" role="dialog" aria-modal="true" aria-labelledby="fl-cases-title">
        <header className="fl-cases-header">
          <div><span><FolderOpen /> YOUR RESEARCH SHELF</span><h2 id="fl-cases-title">Saved case files</h2><p>Pick up where an earlier question left off. Your reports stay on this browser until you export or clear them.</p></div>
          <button type="button" className="fl-cases-close" onClick={onClose} aria-label="Close saved case files"><X /></button>
        </header>
        <div className="fl-cases-scroll">
        {cases.length > 0 && <SavedCaseInsights cases={cases} />}
        {cases.length > 0 && <div className="fl-case-search-row">
          <label className="fl-case-search-input"><span>Search saved reports</span><div><Search aria-hidden="true" /><input type="search" value={caseQuery} onChange={(event) => setCaseQuery(event.target.value)} placeholder="Claim, evidence, source, or text" /></div></label>
          <label><span>Verdict</span><select value={caseVerdict} onChange={(event) => setCaseVerdict(event.target.value)}><option value="all">Any verdict</option><option value="Supported">Supported</option><option value="Refuted">Refuted</option><option value="Not Enough Evidence">Inconclusive</option><option value="Opinion">Opinion</option><option value="Non-Checkable">Not checkable</option></select></label>
          <label><span>Saved</span><select value={caseAge} onChange={(event) => { setCaseAge(event.target.value); setAgeCutoffNow(Date.now()); }}><option value="all">Any time</option><option value="7">Past 7 days</option><option value="30">Past 30 days</option><option value="90">Past 90 days</option></select></label>
          <label><span>Tag</span><select value={caseTag} onChange={(event) => setCaseTag(event.target.value)}><option value="all">Any tag</option>{availableTags.map((tag) => <option value={tag} key={tag}>{tag}</option>)}</select></label>
          <span className="fl-case-search-count">{visibleCases.length} of {cases.length}</span>
          {hasCaseFilters && <button type="button" className="fl-case-search-clear" onClick={clearCaseFilters}>Clear</button>}
        </div>}
        {cases.length === 0 ? (
          <div className="fl-cases-empty"><span>📂</span><h3>Your shelf is ready</h3><p>Save an analysis report to revisit the claim, evidence, and verdict here.</p></div>
        ) : visibleCases.length ? (
          <div className="fl-cases-list">
            {visibleCases.map((item) => {
              const verdict = item.results?.factCheck?.overallVerdict || "Case file";
              const savedDate = item.savedAt ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(item.savedAt)) : "Saved case";
              return (
                <article className="fl-casefile-item" key={item.id}>
                  <button type="button" className="fl-casefile-open" onClick={() => onOpen(item)}>
                    <span className="fl-casefile-mark"><FileText /></span>
                    <span className="fl-casefile-copy"><b>{item.pinned && <span className="fl-casefile-pinned-mark">PINNED · </span>}{item.title || item.originalText || "Untitled case"}</b><small>{savedDate} <i>·</i> {item.results?.factCheck?.subClaims?.length || 0} claims</small></span>
                    <span className="fl-casefile-verdict">{verdict}</span>
                    <ChevronRight className="fl-casefile-arrow" />
                  </button>
                  {currentResults && item.originalText.trim() === currentText?.trim() && <button type="button" className="fl-casefile-compare" onClick={() => onCompare(item)} title="Compare this saved run with the current result">Compare</button>}
                  <button type="button" onClick={() => onTogglePin(item.id)} className={`fl-casefile-pin${item.pinned ? " is-pinned" : ""}`} aria-label={item.pinned ? "Unpin case file" : "Pin case file"} aria-pressed={!!item.pinned} title={item.pinned ? "Unpin case file" : "Pin case file"}><Bookmark />{item.pinned ? "Pinned" : "Pin"}</button>
                  <button type="button" onClick={() => onDelete(item.id)} className="fl-casefile-delete" aria-label={`Delete saved case ${item.title || "case file"}`} title="Delete case file"><Trash2 /></button>
                  <CaseTagEditor tags={Array.isArray(item.tags) ? item.tags : []} onUpdate={(tags) => onUpdateTags(item.id, tags)} />
                </article>
              );
            })}
          </div>
        ) : <div className="fl-cases-empty fl-case-no-matches"><span>🔎</span><h3>No case files match</h3><p>Adjust a filter or search another phrase.</p><button type="button" onClick={clearCaseFilters}>Clear search and filters</button></div>}
        </div>
        <footer className="fl-cases-footer"><div className="fl-case-backup-actions"><span><ShieldCheck /> Stored locally on this browser</span><div><button type="button" onClick={onExport} disabled={!cases.length}><FileText />Export backup</button><button type="button" onClick={() => importInputRef.current?.click()}><Upload />Import backup</button><input ref={importInputRef} type="file" accept="application/json,.json" hidden onChange={(event) => { const file = event.target.files?.[0]; if (file) onImport(file); event.target.value = ""; }} /></div></div><button type="button" onClick={onClose}>Done</button></footer>
      </section>
    </div>
  );
}

function ResultGlossary({ open, isHate }) {
  if (!open) return null;
  const entries = [
    ["BM25 keyword score", "A measure of how closely the claim’s words match words in a retrieved passage. It uses a raw score, not a percentage."],
    ["Semantic similarity", "A measure of how closely the claim and passage are related in meaning. A high match alone does not prove the claim."],
    ["Model confidence", "How strongly the model chose its displayed verdict. It is not the probability that the claim is true."],
    ["NLI comparison", "The model compares a claim with a passage and judges whether the passage supports it, contradicts it, or gives too little information."],
    ...(isHate ? [["Hate speech cue", "A phrase returned for review by the current prototype. A flagged phrase alone does not establish harmful intent or determine the classification."]] : []),
  ];
  return (
    <section className="fl-result-glossary" aria-label="Plain language glossary">
      <div className="fl-result-glossary-head"><div><span>PLAIN LANGUAGE</span><h2>Result glossary</h2></div><span className="fl-glossary-spark">Aa</span></div>
      <div className="fl-result-glossary-grid">
        {entries.map(([term, definition], index) => <article key={term} style={{ animationDelay: `${index * 0.05}s` }}><span>{String(index + 1).padStart(2, "0")}</span><div><h3>{term}</h3><p>{definition}</p></div></article>)}
      </div>
    </section>
  );
}

function HistoryComparisonDialog({ savedCase, currentResult, onClose }) {
  const previousClaims = savedCase.results?.factCheck?.subClaims || [];
  const currentClaims = currentResult.results?.factCheck?.subClaims || [];
  const normalizeClaim = (value) => (value || "").normalize("NFKC").toLocaleLowerCase().replace(/\s+/g, " ").trim();
  const currentByText = new Map(currentClaims.map((claim) => [normalizeClaim(claim.text), claim]));
  const previousTexts = new Set(previousClaims.map((claim) => normalizeClaim(claim.text)));
  const rows = [
    ...previousClaims.map((before) => ({ before, after: currentByText.get(normalizeClaim(before.text)) || null })),
    ...currentClaims.filter((after) => !previousTexts.has(normalizeClaim(after.text))).map((after) => ({ before: null, after })),
  ];
  const displayResult = (claim) => claim ? (claim.status === "Fact" ? claim.verdict || "Not Enough Evidence" : claim.status) : "Not present";
  const verdictTone = (value) => value === "Supported" ? "supported" : value === "Refuted" ? "refuted" : value === "Not Enough Evidence" ? "inconclusive" : "neutral";
  const changedCount = rows.filter(({ before, after }) => displayResult(before) !== displayResult(after)).length;
  const confidenceDelta = (before, after) => before?.confidence != null && after?.confidence != null ? Number(after.confidence) - Number(before.confidence) : null;

  return (
    <div className="fl-cases-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section className="fl-history-compare" role="dialog" aria-modal="true" aria-labelledby="fl-history-compare-title">
        <header className="fl-cases-header"><div><span><RefreshCw /> CASE FILE COMPARISON</span><h2 id="fl-history-compare-title">What changed over time?</h2><p>{changedCount} claim result{changedCount === 1 ? "" : "s"} changed between saved checks of the same text.</p></div><button type="button" className="fl-cases-close" onClick={onClose} aria-label="Close comparison"><X /></button></header>
        <div className="fl-history-version-row"><span><small>SAVED RUN</small><b>{savedCase.savedAt ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(savedCase.savedAt)) : "Earlier"}</b></span><ArrowRight /><span><small>CURRENT RUN</small><b>{currentResult.results?.factCheck?.analysisTimeMs != null ? `${currentResult.results.factCheck.analysisTimeMs} ms analysis` : "Latest check"}</b></span></div>
        <div className="fl-history-rows">
          {rows.length === 0 ? <p className="fl-history-empty">No claims were available in these case files.</p> : rows.map(({ before, after }, index) => {
            const oldVerdict = displayResult(before);
            const newVerdict = displayResult(after);
            const didChange = oldVerdict !== newVerdict;
            const delta = confidenceDelta(before, after);
            return <article className={`fl-history-row${didChange ? " has-changed" : ""}`} key={`${normalizeClaim(before?.text || after?.text)}-${index}`}>
              <div className="fl-history-claim"><span>{String(index + 1).padStart(2, "0")}</span><b>{after?.text || before?.text}</b>{didChange && <i>Changed</i>}</div>
              <div className="fl-history-verdicts"><span><small>Saved</small><b className={`tone-${verdictTone(oldVerdict)}`}>{oldVerdict}</b>{before?.confidence != null && <em>{before.confidence}% confidence</em>}</span><ArrowRight /><span><small>Current</small><b className={`tone-${verdictTone(newVerdict)}`}>{newVerdict}</b>{after?.confidence != null && <em>{after.confidence}% confidence</em>}</span>{delta != null && <strong className={delta > 0 ? "delta-up" : delta < 0 ? "delta-down" : ""}>{delta > 0 ? "+" : ""}{delta} points</strong>}</div>
            </article>;
          })}
        </div>
        <footer className="fl-cases-footer"><span><ShieldCheck /> A changed verdict means the runs differed, not that the newer result is automatically correct.</span><button type="button" onClick={onClose}>Done</button></footer>
      </section>
    </div>
  );
}

function DualLensOverview({ factCheck, hateSpeech, onSelect }) {
  const factualClaims = factCheck.subClaims.filter((claim) => claim.status === "Fact");
  const checkedCount = factualClaims.filter((claim) => claim.verdict === "Supported" || claim.verdict === "Refuted").length;
  const cueCount = Array.isArray(hateSpeech?.cues) ? hateSpeech.cues.length : 0;
  const factVerdict = factCheck.allOpinion ? "Context review" : factCheck.overallVerdict || "Review complete";
  return (
    <section className="fl-dual-lens-overview" aria-label="Dual lens report overview">
      <div className="fl-dual-lens-heading"><span className="fl-dual-lens-orbit"><Sparkles /></span><div><span>TWO LENSES, ONE CASE FILE</span><h2>See the full picture</h2><p>Factual accuracy and language context are reviewed separately.</p></div></div>
      <div className="fl-dual-lens-cards">
        <button type="button" className="fl-dual-lens-card fact-lens-card" onClick={() => onSelect("factcheck")}>
          <span className="fl-dual-card-label"><span className="fl-dual-card-index">01</span><ShieldCheck /> FACT CHECK</span>
          <strong className="fl-dual-result" style={{ color: VERDICT_TEXT_COLOR[factCheck.overallVerdict] || C.brand }}>{factVerdict}</strong>
          <span className="fl-dual-card-meta">{checkedCount} of {factualClaims.length} factual claims have a supported or refuted verdict{factCheck.overallConfidence == null ? "" : ` · ${factCheck.overallConfidence}% model confidence`}</span>
          <span className="fl-dual-card-action">Open fact check <ArrowUpRight /></span>
        </button>
        <span className="fl-dual-lens-bridge" aria-hidden="true"><span>↔</span></span>
        <button type="button" className="fl-dual-lens-card language-lens-card" onClick={() => onSelect("hatespeech")}>
          <span className="fl-dual-card-label"><span className="fl-dual-card-index">02</span><Languages /> HATE SPEECH REVIEW <i>PROTOTYPE</i></span>
          <strong className="fl-dual-result">{hateSpeech?.classification || "No preview"}</strong>
          <span className="fl-dual-card-meta">{cueCount} phrase{cueCount === 1 ? "" : "s"} returned{hateSpeech?.target && hateSpeech.target !== "None" ? ` · Likely target: ${hateSpeech.target}` : " · No target identified"}</span>
          <span className="fl-dual-card-caveat">Keyword based preview, not a trained classifier.</span>
          <span className="fl-dual-card-action">Open language review <ArrowUpRight /></span>
        </button>
      </div>
    </section>
  );
}

function ResultsScreen({ originalText, results, onReset, onCopied, comparison, compareBusy, onCompare, onSaveCase, isSaved, onOpenCases, onReviewFeedback, activeReportTab = "factcheck", onReportTabChange = () => {} }) {
  const [guidedOpen, setGuidedOpen] = useState(false);
  const [glossaryOpen, setGlossaryOpen] = useState(false);
  const tab = activeReportTab;
  const [scrolled, setScrolled] = useState(false);
  const tabs = [
    { id: "factcheck", label: "Fact Check Report" },
    { id: "hatespeech", label: "Hate Speech Module" },
  ];
  const activeIdx = tabs.findIndex((t) => t.id === tab);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    window.addEventListener("scroll", onScroll);
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
     <div className="fl-scene-results fl-page-enter relative min-h-screen overflow-x-clip px-6 py-10" style={{ backgroundColor: C.paper }}>
      <CursorPixelGrid palette="warm" />
      <div className="fl-backdrop" aria-hidden="true" />
      <div className="relative z-10 w-full">
        <div
          className="fl-result-nav sticky top-0 z-40 -mx-6 px-6 py-3 mb-8 flex items-center justify-between fl-fade-up"
          style={{
            backgroundColor: scrolled ? `${C.paper}F2` : "transparent",
            backdropFilter: scrolled ? "blur(6px)" : "none",
            borderBottom: scrolled ? `2px solid ${C.line}` : "2px solid transparent",
            transition: "background-color 0.2s ease, border-color 0.2s ease",
          }}
        >
          <Logo compact={scrolled} />
          <div className="flex items-center gap-3">
            <button type="button" onClick={onOpenCases} className="fl-cases-action"><FolderOpen /><span>Case files</span></button>
            <button type="button" onClick={onSaveCase} disabled={isSaved} className={`fl-save-case${isSaved ? " is-saved" : ""}`}><span>{isSaved ? <Check /> : <Bookmark />}</span><span>{isSaved ? "Saved" : "Save case"}</span></button>
            <button type="button" onClick={() => setGlossaryOpen((value) => !value)} aria-expanded={glossaryOpen} className={`fl-glossary-toggle${glossaryOpen ? " is-open" : ""}`}><HelpCircle /><span>{glossaryOpen ? "Hide glossary" : "Glossary"}</span></button>
            <PresentationToggle />
            <ThemeToggle />
            {tab === "factcheck" && <button type="button" onClick={() => setGuidedOpen(true)} className="fl-guided-launch"><Play /> <span>Walk through report</span></button>}
            <button onClick={onReset} className="fl-reset-btn inline-flex items-center gap-1.5 text-sm font-semibold" style={{ color: C.inkSoft, fontFamily: BODY }}>
              <ArrowLeft className="w-4 h-4" />
              New check
            </button>
          </div>
        </div>

        <div className="fl-investigation-chapters fl-result-chapters" aria-label="Review progress">
          <span className="is-complete"><b>01</b> YOUR QUESTION</span><i className="is-complete" />
          <span className="is-complete"><b>02</b> FOLLOW THE EVIDENCE</span><i className="is-complete" />
          <span className="is-current"><b>03</b> YOUR ANSWER</span>
        </div>
        <div className="flex items-center gap-2 mb-3 fl-fade-up">
          <Sparkles className="w-3.5 h-3.5" style={{ color: C.brand }} />
            <span className="text-xs" style={{ color: C.inkFaint, fontFamily: BODY }}>
            The question you brought in, followed through evidence and language context.
          </span>
        </div>

        <section className="fl-investigation-outcome fl-fade-up" aria-label="Your question and FactLens response">
          <div className="fl-investigation-outcome-marker"><span>03</span><i /></div>
          <div className="fl-investigation-outcome-copy">
            <span>YOUR QUESTION, IN CONTEXT</span>
            <h1>{results.hateSpeech?.classification && results.hateSpeech.classification !== "Normal" ? "We checked the claim. We reviewed the language." : "You brought a claim. Here is what the record says."}</h1>
            <blockquote dir="auto">“{originalText}”</blockquote>
            <p>Fact checking and hate speech review stay separate, so each answer is clear about what it can support.</p>
          </div>
          <div className="fl-investigation-outcome-lenses" aria-hidden="true"><span><ShieldCheck /> FACT CHECK</span><i /><span><Languages /> HATE REVIEW</span></div>
        </section>

        <DualLensOverview factCheck={results.factCheck} hateSpeech={results.hateSpeech} onSelect={onReportTabChange} />

        <ResultGlossary open={glossaryOpen} isHate={tab === "hatespeech"} />

        <div className="relative grid grid-cols-2 mb-7 fl-fade-up" style={{ borderBottom: `2px solid ${C.line}` }}>
          {tabs.map((t) => (
            <button
              key={t.id}
              onClick={() => onReportTabChange(t.id)}
              className="fl-tab-btn relative py-3 text-sm font-semibold flex items-center justify-center gap-2 transition-colors duration-150"
              style={{ color: tab === t.id ? C.ink : C.inkFaint, fontFamily: BODY }}
            >
              {t.label}
              {t.id === "hatespeech" && (
                <span className="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider" style={{ backgroundColor: "#FEF3C7", color: "#B45309", border: "1px solid #FCD34D" }}>
                  In progress
                </span>
              )}
            </button>
          ))}
          <div
            className="absolute bottom-[-2px] h-[3px] rounded-full"
            style={{
              backgroundColor: C.brand,
              width: "50%",
              left: `${activeIdx * 50}%`,
              transition: "left 0.25s cubic-bezier(.2,.8,.2,1)",
            }}
          />
        </div>

        {tab === "factcheck" ? (
          <>
            <ModeComparison data={results.factCheck} comparison={comparison} busy={compareBusy} onCompare={onCompare} />
            <FactCheckReport key={`fc-${originalText}`} data={results.factCheck} originalText={originalText} onCopied={onCopied} isLiveBackend={!!results.isLiveBackend} onReviewFeedback={onReviewFeedback} />
          </>
        ) : (
          <HateSpeechReport originalText={originalText} analysis={results.hateSpeech} />
        )}
      </div>
      {guidedOpen && <GuidedReport data={results.factCheck} originalText={originalText} onClose={() => setGuidedOpen(false)} />}
    </div>
  );
}

// ---------------------------------------------------------------------------
// APP
// ---------------------------------------------------------------------------

export default function App() {
  const currentTheme = useTheme();
  const [screen, setScreen] = useState("input");
  const [text, setText] = useState("");
  const [analyzedText, setAnalyzedText] = useState("");
  const [results, setResults] = useState(null);
  const [savedCases, setSavedCases] = useState(() => {
    try {
      const stored = JSON.parse(window.localStorage.getItem(SAVED_CASES_STORAGE_KEY) || "[]");
      return Array.isArray(stored) ? stored.filter((item) => item && item.id && typeof item.originalText === "string" && item.results?.factCheck) : [];
    } catch { return []; }
  });
  const [casesOpen, setCasesOpen] = useState(false);
  const [historyComparison, setHistoryComparison] = useState(null);
  const [activeSavedCaseId, setActiveSavedCaseId] = useState(null);
  const [openedCaseRevision, setOpenedCaseRevision] = useState(0);
  const [stageIndex, setStageIndex] = useState(0);
  const [pendingRetry, setPendingRetry] = useState(false);
  const [pendingWikipedia, setPendingWikipedia] = useState(false);
  const [pendingCorefCount, setPendingCorefCount] = useState(0);
  const [toast, setToast] = useState(null);
  const [shake, setShake] = useState(0);
  // live trace of the running analysis (streamed from the backend); "offline" shows the old timed animation instead
  const [trace, setTrace] = useState(emptyTrace);
  const [traceMode, setTraceMode] = useState("live");
  const [traceReceived, setTraceReceived] = useState(false);
  // "baseline" keeps the local corpora + Wikipedia pipeline; "enhanced" adds the online context services
  const [mode, setMode] = useState("baseline");
  const [reportTab, setReportTab] = useState("factcheck");
  const [audioLang, setAudioLang] = useState("en-US");
  const [audioStatus, setAudioStatus] = useState("");
  // the other mode's result for the same claim, when the user asks to compare
  const [comparison, setComparison] = useState(null);
  const [compareBusy, setCompareBusy] = useState(false);

  const [workspaceId, setWorkspaceId] = useState(getInitialWorkspaceId);
  const [workspaceStatus, setWorkspaceStatus] = useState(() => getInitialWorkspaceId() ? "connecting" : "connecting");
  const workspaceClientId = useRef(globalThis.crypto?.randomUUID?.() || `client-${Date.now()}-${Math.random().toString(36).slice(2)}`);
  const skipWorkspacePublishRef = useRef(false);
  const lastWorkspacePayloadRef = useRef("");
  const highestWorkspaceRevisionRef = useRef(0);

  useEffect(() => {
    if (workspaceId) return;
    let active = true;
    fetch(`${API_BASE}/api/workspaces/default`)
      .then((response) => {
        if (!response.ok) throw new Error("Default workspace unavailable");
        return response.json();
      })
      .then((data) => {
        if (!active) return;
        highestWorkspaceRevisionRef.current = data.revision || 0;
        setWorkspaceId(data.workspace_id);
        setWorkspaceInUrl(data.workspace_id);
        try { window.localStorage.setItem(SHARED_WORKSPACE_STORAGE_KEY, data.workspace_id); } catch { /* URL remains the shared link. */ }
        setWorkspaceStatus("connecting");
      })
      .catch(() => { if (active) setWorkspaceStatus("unavailable"); });
    return () => { active = false; };
  }, [workspaceId]);

  const transitionScreen = (nextScreen) => {
    const update = () => setScreen(nextScreen);
    if (typeof document !== "undefined" && document.startViewTransition && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      try { document.startViewTransition(() => flushSync(update)); return; } catch { /* fall through if a transition is already running */ }
    }
    update();
  };

  // the analysis with live progress: events from /api/analyze/stream (one json object per line) go to onEvent while it runs and
  // the last line carries the result. a backend without the stream endpoint, or a proxy that breaks streaming before anything
  // arrived, falls back to the plain /api/analyze call (no live events then)
  const requestAnalysisJson = async (cleanText, onEvent, requestedMode = "baseline") => {
    const init = { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: cleanText, mode: requestedMode }) };
    let received = false;
    try {
      const res = await fetch(`${API_BASE}/api/analyze/stream`, init);
      if (!res.ok || !res.body) throw new Error(`API error: ${res.status}`);
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let result = null;
      const handleLine = (line) => {
        if (!line.trim()) return;
        const event = JSON.parse(line);
        received = true;
        if (event.event === "result") result = event.data;
        else if (event.event === "error") throw new Error(event.message);
        else onEvent(event);
      };
      for (;;) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        let newline = buffer.indexOf("\n");
        while (newline >= 0) {
          handleLine(buffer.slice(0, newline));
          buffer = buffer.slice(newline + 1);
          newline = buffer.indexOf("\n");
        }
      }
      handleLine(buffer);
      if (!result) throw new Error("The stream ended without a result");
      return result;
    } catch (streamError) {
      if (received) throw streamError;
    }
    const res = await fetch(`${API_BASE}/api/analyze`, init);
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  };

  const fetchRealAnalysis = async (cleanText, onEvent, requestedMode = "baseline") => {
    try {
      const json = await requestAnalysisJson(cleanText, onEvent, requestedMode);
      const isUrdu = json.language === "ur" || json.fact_check.language === "ur";
      return {
        isLiveBackend: true,
        language: json.language || "en",
        originalTextEn: json.original_text_en,
        factCheck: {
          language: json.fact_check.language || json.language || "en",
          originalTextEn: json.original_text_en,
          overallVerdict: json.fact_check.overall_verdict,
          overallVerdictUr: json.fact_check.overall_verdict_ur,
          overallConfidence: json.fact_check.overall_confidence,
          allOpinion: json.fact_check.all_opinion,
          usedRetry: json.fact_check.used_retry,
          usedWikipediaFallback: json.fact_check.used_wikipedia_fallback,
          decompositionMethod: json.fact_check.decomposition_method || "rules",
          // which pipeline ran, what the online services did, and the server-measured analysis wall time
          mode: json.fact_check.mode || requestedMode,
          usedOnlineRetrieval: !!json.fact_check.used_online_retrieval,
          onlineServices: json.fact_check.online_services || [],
          onlineErrors: json.fact_check.online_errors || [],
          analysisTimeMs: json.fact_check.analysis_time_ms != null ? json.fact_check.analysis_time_ms : null,
          corefResolutions: json.fact_check.coref_resolutions.map((r) => ({
            from: r.from_mention,
            to: r.to_mention,
          })),
          subClaims: json.fact_check.sub_claims.map((c) => ({
            text: (isUrdu && c.text_ur) ? c.text_ur : c.text,
            textEn: c.text,
            textUr: c.text_ur,
            sourceText: c.source_text || undefined,
            resolvedText: c.resolved_text || undefined,
            status: c.status,
            statusUr: c.status_ur,
            reason: (isUrdu && c.reason_ur) ? c.reason_ur : c.reason,
            reasonEn: c.reason,
            tenseNote: c.tense_note || undefined,
            verdict: c.verdict || "Not Enough Evidence",
            verdictUr: c.verdict_ur,
            confidence: c.confidence || 50,
            evidence: (isUrdu && c.evidence_ur) ? c.evidence_ur : (c.evidence || "No evidence found in local corpus."),
            evidenceEn: c.evidence,
            // urdu evidence the backend did not translate in time; fetched from /api/translate after the verdict
            evidenceUrPending: !!(isUrdu && c.evidence_ur_pending && c.evidence),
            source: c.source || "Local Evidence Corpus",
            sourceTitle: c.source_title || undefined,
            sourceId: c.source_id || undefined,
            bm25Score: c.bm25_score != null ? c.bm25_score : null,
            embeddingScore: c.embedding_score != null ? c.embedding_score : null,
            // not enough evidence: wikipedia sentences about the same subject that do not settle the claim
            relatedEvidence: c.related_evidence || [],
            evidenceConflicts: c.evidence_conflicts || [],
            // enhanced mode: linked online context for this claim, and how the services answered
            onlineChecked: !!c.online_checked,
            onlineServices: c.online_services || [],
            onlineEvidence: c.online_evidence || [],
            onlineErrors: c.online_errors || [],
            onlineElapsedMs: c.online_elapsed_ms != null ? c.online_elapsed_ms : null,
            searchTrail: (c.bm25_score != null || c.wikipedia_checked || c.online_checked) ? [
              ...(c.bm25_score != null ? [
                { label: `BM25 keyword score: ${c.bm25_score}`, state: "done" },
                { label: `Semantic embedding score: ${c.embedding_score}`, state: "done" },
                { label: `Retrieved evidence verdict: ${c.verdict_ur || c.verdict}`, state: c.verdict === "Supported" ? "done" : "warn" },
              ] : []),
              ...(c.wikipedia_checked ? [
                (c.source || "").includes("Wikipedia")
                  ? { label: `Wikipedia lookup: ${c.verdict_ur || c.verdict} (${c.source})`, state: "info" }
                  : { label: `Wikipedia lookup: no clear evidence. ${c.wikipedia_note}`, state: "info" },
              ] : []),
              ...(c.online_checked ? [
                (c.online_evidence || []).length > 0
                  ? { label: `Online retrieval (${(c.online_services || []).join(" + ")}): ${c.online_evidence.length} context item${c.online_evidence.length > 1 ? "s" : ""}`, state: "info" }
                  : { label: "Online retrieval: checked, no context found", state: "warn" },
              ] : []),
            ] : undefined,
          })),
        },
        hateSpeech: {
          classification: json.hate_speech.classification,
          target: json.hate_speech.target,
          cues: json.hate_speech.cues,
          reason: json.hate_speech.reason,
        },
      };
    } catch {
      return null;
    }
  };

  // urdu evidence is translated after the verdict arrives (it takes about a second per passage), in one batched request
  const translateEvidenceToUrdu = async (texts) => {
    try {
      const res = await fetch(`${API_BASE}/api/translate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texts, source_lang: "en", target_lang: "ur" }),
      });
      if (!res.ok) return null;
      const json = await res.json();
      return Array.isArray(json.translations) && json.translations.length === texts.length ? json.translations : null;
    } catch {
      return null;
    }
  };

  const analysisRunRef = useRef(0);

  const runAnalysis = async (inputText, exampleId) => {
    const clean = inputText.trim();
    if (!clean) { setShake((s) => s + 1); return; }
    setActiveSavedCaseId(null);
    setAnalyzedText(clean);
    transitionScreen("loading");
    setStageIndex(0);
    analysisRunRef.current += 1;
    const runId = analysisRunRef.current;
    setTrace(emptyTrace());
    setTraceMode("live");
    setTraceReceived(false);
    setComparison(null);
    setCompareBusy(false);

    // Call real backend first; fall back to offline simulation if backend is unreachable
    let streamed = false;
    const realData = await fetchRealAnalysis(clean, (event) => {
      if (analysisRunRef.current !== runId) return;
      streamed = true;
      setTraceReceived(true);
      setTrace((previous) => applyTraceEvent(previous, event));
    }, mode);
    const data = realData || (exampleId && MOCK_RESPONSES[exampleId] ? MOCK_RESPONSES[exampleId] : mockAnalyze(clean));
    setPendingRetry(!!data.factCheck.usedRetry);
    setPendingWikipedia(!!data.factCheck.usedWikipediaFallback);
    setPendingCorefCount(data.factCheck.corefResolutions.length);

    // start the urdu evidence translation now, while the stage animation plays; English evidence is shown until it lands
    let latest = data;
    const pendingIndexes = data.factCheck.subClaims
      .map((c, index) => (c.evidenceUrPending ? index : -1))
      .filter((index) => index >= 0);
    if (pendingIndexes.length > 0) {
      translateEvidenceToUrdu(pendingIndexes.map((index) => data.factCheck.subClaims[index].evidenceEn)).then((translations) => {
        if (!translations || analysisRunRef.current !== runId) return;
        const withUrdu = (d) => ({
          ...d,
          factCheck: {
            ...d.factCheck,
            subClaims: d.factCheck.subClaims.map((c, index) => {
              const position = pendingIndexes.indexOf(index);
              return position >= 0 ? { ...c, evidence: translations[position], evidenceUrPending: false } : c;
            }),
          },
        });
        latest = withUrdu(latest);
        setResults((previous) => (previous && previous.runId === runId ? withUrdu(previous) : previous));
      });
    }

    if (realData && streamed) {
      // the work already played out live in the trace: let the finished trace show for a moment, then the report
      setTrace((previous) => ({ ...previous, finished: true }));
      setTimeout(() => {
        if (analysisRunRef.current !== runId) return;
        setResults({ ...latest, runId });
        transitionScreen("results");
      }, 900);
      return;
    }
    // no live events (offline demo data, or a backend without the stream): the timed stage animation
    setTraceMode("offline");

    let i = 0;
    const advance = () => {
      i += 1;
      setStageIndex(i);
      if (i >= STAGES.length) {
        setResults({ ...latest, runId });
        transitionScreen("results");
        return;
      }
      const leavingSufficiencyWithExtra = i === SUFFICIENCY_STAGE_INDEX + 1 && data.factCheck.usedRetry;
      const delay = data.factCheck.usedWikipediaFallback && leavingSufficiencyWithExtra ? 1450 : leavingSufficiencyWithExtra ? 950 : 340;
      setTimeout(advance, delay);
    };
    setTimeout(advance, 340);
  };

  // run the same claim through the other mode once, and keep both results for the comparison panel
  const compareModes = async () => {
    if (!results || compareBusy || !results.factCheck.mode) return;
    const runId = results.runId;
    const currentMode = results.factCheck.mode || "baseline";
    const otherMode = currentMode === "enhanced" ? "baseline" : "enhanced";
    setCompareBusy(true);
    setComparison(null);
    const startedAt = performance.now();
    const other = await fetchRealAnalysis(analyzedText, () => {}, otherMode);
    if (analysisRunRef.current !== runId) return; // a newer analysis took over while this one ran
    setCompareBusy(false);
    if (!other || !other.factCheck.mode) {
      setComparison({ error: `Could not reach the backend to run the ${otherMode} mode, so no measurements are shown.` });
      return;
    }
    const baseline = currentMode === "baseline" ? results.factCheck : other.factCheck;
    const enhanced = currentMode === "enhanced" ? results.factCheck : other.factCheck;
    setComparison({ baseline, enhanced, clientMs: Math.round(performance.now() - startedAt) });
  };

  const updateReviewFeedback = (feedback) => {
    if (!results?.factCheck) return;
    const nextResults = { ...results, factCheck: { ...results.factCheck, reviewFeedback: feedback } };
    setResults(nextResults);
    if (!activeSavedCaseId) return;
    const nextCases = savedCases.map((item) => item.id === activeSavedCaseId ? { ...item, results: nextResults } : item);
    try {
      window.localStorage.setItem(SAVED_CASES_STORAGE_KEY, JSON.stringify(nextCases));
      setSavedCases(nextCases);
      setToast("Feedback saved with this case file");
    } catch {
      setToast("Feedback is shown here but could not be stored in this case file");
    }
  };

  const saveCurrentCase = () => {
    if (!results || activeSavedCaseId) return;
    const id = globalThis.crypto?.randomUUID?.() || `case-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const item = {
      id,
      originalText: analyzedText,
      title: analyzedText.trim().replace(/\s+/g, " ").slice(0, 110),
      savedAt: new Date().toISOString(),
      results,
    };
    const nextCases = [item, ...savedCases].slice(0, 12);
    try {
      window.localStorage.setItem(SAVED_CASES_STORAGE_KEY, JSON.stringify(nextCases));
      setSavedCases(nextCases);
      setActiveSavedCaseId(id);
      setToast("Case file saved on this browser");
    } catch {
      setToast("Browser storage is full. This case was not saved");
    }
  };

  const openSavedCase = (item) => {
    if (!item?.results?.factCheck || typeof item.originalText !== "string") {
      setToast("This saved case file is incomplete and could not be opened");
      return;
    }
    setAnalyzedText(item.originalText);
    setResults(item.results);
    setActiveSavedCaseId(item.id);
    setMode(item.results.factCheck.mode || "baseline");
    setComparison(null);
    setCompareBusy(false);
    setCasesOpen(false);
    setHistoryComparison(null);
    setOpenedCaseRevision((revision) => revision + 1);
    transitionScreen("results");
    window.scrollTo(0, 0);
  };

  const deleteSavedCase = (id) => {
    const nextCases = savedCases.filter((item) => item.id !== id);
    try {
      window.localStorage.setItem(SAVED_CASES_STORAGE_KEY, JSON.stringify(nextCases));
      setSavedCases(nextCases);
      if (activeSavedCaseId === id) setActiveSavedCaseId(null);
      setToast("Case file removed");
    } catch {
      setToast("Could not update browser storage");
    }
  };

  const updateSavedCase = (id, changes) => {
    const nextCases = savedCases.map((item) => item.id === id ? { ...item, ...changes } : item);
    try {
      window.localStorage.setItem(SAVED_CASES_STORAGE_KEY, JSON.stringify(nextCases));
      setSavedCases(nextCases);
    } catch {
      setToast("Could not update saved case details");
    }
  };
  const toggleSavedCasePin = (id) => {
    const item = savedCases.find((savedCase) => savedCase.id === id);
    if (item) updateSavedCase(id, { pinned: !item.pinned });
  };
  const updateSavedCaseTags = (id, tags) => updateSavedCase(id, { tags });

  const exportSavedCases = () => {
    if (!savedCases.length) return;
    const backup = { format: "factlens.case.shelf", version: 1, exportedAt: new Date().toISOString(), cases: savedCases };
    const blobUrl = URL.createObjectURL(new Blob([JSON.stringify(backup, null, 2)], { type: "application/json" }));
    const anchor = document.createElement("a");
    anchor.href = blobUrl;
    anchor.download = `FactLens_Case_Shelf_${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
    setToast("Saved case backup downloaded");
  };

  const importSavedCases = async (file) => {
    if (!file || file.size > 20 * 1024 * 1024) {
      setToast("Backup file is too large to import");
      return;
    }
    const isRecord = (value) => value && typeof value === "object" && !Array.isArray(value);
    const safeString = (value, limit = 20000) => typeof value === "string" ? value.slice(0, limit) : "";
    const safeStringList = (value) => Array.isArray(value) ? value.filter((entry) => typeof entry === "string").slice(0, 100) : [];
    const safeScore = (value) => value == null || value === "" ? null : Number.isFinite(Number(value)) ? Number(value) : null;
    const safeWebUrl = (value) => {
      try {
        const url = new URL(value);
        return ["https:", "http:"].includes(url.protocol) ? url.href : "";
      } catch { return ""; }
    };
    const normalizeCase = (item) => {
      if (!isRecord(item) || typeof item.id !== "string" || !item.id || typeof item.originalText !== "string" || !isRecord(item.results) || !isRecord(item.results.factCheck)) return null;
      const factCheck = item.results.factCheck;
      if (!Array.isArray(factCheck.subClaims)) return null;
      const subClaims = factCheck.subClaims.filter((claim) => isRecord(claim) && typeof claim.text === "string").slice(0, 100).map((claim) => {
        const safeClaim = { ...claim, text: safeString(claim.text), status: ["Fact", "Opinion", "Non-Checkable"].includes(claim.status) ? claim.status : "Non-Checkable" };
        ["textEn", "textUr", "sourceText", "resolvedText", "statusUr", "reason", "reasonEn", "verdictUr", "evidence", "evidenceEn", "source", "sourceTitle", "sourceId", "note"].forEach((key) => { safeClaim[key] = safeString(claim[key]); });
        safeClaim.verdict = safeString(claim.verdict, 100) || "Not Enough Evidence";
        safeClaim.confidence = safeScore(claim.confidence);
        safeClaim.embeddingScore = safeScore(claim.embeddingScore);
        safeClaim.bm25Score = safeScore(claim.bm25Score);
        safeClaim.relatedEvidence = Array.isArray(claim.relatedEvidence) ? claim.relatedEvidence.filter(isRecord).slice(0, 30).map((entry) => ({ text: safeString(entry.text), source: safeString(entry.source, 500) })) : [];
        safeClaim.evidenceConflicts = Array.isArray(claim.evidenceConflicts) ? claim.evidenceConflicts.filter((entry) => isRecord(entry) && ["Supported", "Refuted"].includes(entry.verdict)).slice(0, 4).map((entry) => ({ verdict: safeString(entry.verdict, 100), confidence: safeScore(entry.confidence), evidence: safeString(entry.evidence, 12000), source: safeString(entry.source, 500), source_title: safeString(entry.source_title, 1000), source_id: safeString(entry.source_id, 500) })) : [];
        safeClaim.onlineEvidence = Array.isArray(claim.onlineEvidence) ? claim.onlineEvidence.filter(isRecord).slice(0, 30).map((entry) => ({ kind: safeString(entry.kind, 100), title: safeString(entry.title, 1000), publisher: safeString(entry.publisher, 500), date: safeString(entry.date, 100), rating: safeString(entry.rating, 300), url: safeWebUrl(entry.url), snippet: safeString(entry.snippet || entry.description || entry.text, 4000) })) : [];
        safeClaim.onlineErrors = safeStringList(claim.onlineErrors);
        safeClaim.onlineServices = safeStringList(claim.onlineServices);
        safeClaim.searchTrail = Array.isArray(claim.searchTrail) ? claim.searchTrail.filter(isRecord).slice(0, 40).map((step) => ({ label: safeString(step.label, 1000), state: safeString(step.state, 80) })) : [];
        safeClaim.onlineChecked = !!claim.onlineChecked;
        return safeClaim;
      });
      const safeFactCheck = {
        ...factCheck,
        reviewFeedback: isRecord(factCheck.reviewFeedback) && ["helpful", "incorrect"].includes(factCheck.reviewFeedback.rating)
          ? {
              rating: factCheck.reviewFeedback.rating,
              note: safeString(factCheck.reviewFeedback.note, 1200),
              submittedAt: safeString(factCheck.reviewFeedback.submittedAt, 80),
            }
          : null,
        language: factCheck.language === "ur" ? "ur" : "en",
        overallVerdict: safeString(factCheck.overallVerdict, 100) || "Not Enough Evidence",
        overallVerdictUr: safeString(factCheck.overallVerdictUr, 100),
        overallConfidence: safeScore(factCheck.overallConfidence),
        allOpinion: !!factCheck.allOpinion,
        mode: factCheck.mode === "enhanced" ? "enhanced" : "baseline",
        analysisTimeMs: safeScore(factCheck.analysisTimeMs),
        decompositionMethod: safeString(factCheck.decompositionMethod, 100),
        originalTextEn: safeString(factCheck.originalTextEn),
        corefResolutions: Array.isArray(factCheck.corefResolutions) ? factCheck.corefResolutions.filter(isRecord).slice(0, 50).map((entry) => ({ from: safeString(entry.from || entry.from_mention, 500), to: safeString(entry.to || entry.to_mention, 500) })) : [],
        onlineServices: safeStringList(factCheck.onlineServices),
        onlineErrors: safeStringList(factCheck.onlineErrors),
        subClaims,
      };
      const savedAt = typeof item.savedAt === "string" && Number.isFinite(new Date(item.savedAt).getTime()) ? new Date(item.savedAt).toISOString() : new Date().toISOString();
      const tags = Array.isArray(item.tags) ? [...new Set(item.tags.filter((tag) => typeof tag === "string").map((tag) => tag.trim().replace(/\s+/g, " ").slice(0, 24)).filter(Boolean))].slice(0, 6) : [];
      const hateSpeech = isRecord(item.results.hateSpeech) ? { ...item.results.hateSpeech, classification: safeString(item.results.hateSpeech.classification, 100), target: safeString(item.results.hateSpeech.target, 500), reason: safeString(item.results.hateSpeech.reason), cues: safeStringList(item.results.hateSpeech.cues) } : { classification: "No preview available", target: "", reason: "", cues: [] };
      return {
        id: item.id.slice(0, 120), title: safeString(item.title, 500) || item.originalText.slice(0, 110), originalText: item.originalText.slice(0, 20000), savedAt,
        pinned: !!item.pinned, tags,
        results: { ...item.results, isLiveBackend: !!item.results.isLiveBackend, factCheck: safeFactCheck, hateSpeech },
      };
    };
    try {
      const parsed = JSON.parse(await file.text());
      const incoming = Array.isArray(parsed) ? parsed : parsed?.format === "factlens.case.shelf" && Array.isArray(parsed.cases) ? parsed.cases : null;
      if (!incoming) {
        setToast("This is not a FactLens case shelf backup");
        return;
      }
      const validCases = incoming.map(normalizeCase).filter(Boolean);
      if (!validCases.length) {
        setToast("No valid case files were found in this backup");
        return;
      }
      const existingIds = new Set(savedCases.map((item) => item.id));
      const uniqueIncoming = validCases.filter((item, index) => !existingIds.has(item.id) && validCases.findIndex((entry) => entry.id === item.id) === index);
      const combined = [...savedCases, ...uniqueIncoming].sort((a, b) => Number(!!b.pinned) - Number(!!a.pinned) || new Date(b.savedAt).getTime() - new Date(a.savedAt).getTime());
      const nextCases = combined.slice(0, 12);
      const added = nextCases.length - savedCases.length;
      const skipped = incoming.length - added;
      window.localStorage.setItem(SAVED_CASES_STORAGE_KEY, JSON.stringify(nextCases));
      setSavedCases(nextCases);
      setToast(`Imported ${added} case files. ${skipped} skipped or beyond the 12 file limit`);
    } catch {
      setToast("Could not read this backup file");
    }
  };

  const compareSavedCase = (item) => {
    setHistoryComparison({ savedCase: item, currentResult: { originalText: analyzedText, results } });
    setCasesOpen(false);
  };

  const reset = () => { transitionScreen("input"); setText(""); setResults(null); setActiveSavedCaseId(null); setComparison(null); setCompareBusy(false); window.scrollTo(0, 0); };

  const workspaceSnapshot = () => ({
    screen, text, analyzedText, results, mode, comparison, trace, traceMode, traceReceived,
    stageIndex, pendingRetry, pendingWikipedia, pendingCorefCount, reportTab, theme: currentTheme, audioLang, audioStatus,
  });

  const applyWorkspaceSnapshot = useCallback((snapshot) => {
    if (!snapshot || typeof snapshot !== "object") return;
    skipWorkspacePublishRef.current = true;
    if (typeof snapshot.text === "string") setText(snapshot.text);
    if (typeof snapshot.analyzedText === "string") setAnalyzedText(snapshot.analyzedText);
    if (snapshot.results === null || (snapshot.results && typeof snapshot.results === "object")) setResults(snapshot.results);
    if (["input", "loading", "results", "live"].includes(snapshot.screen)) setScreen(snapshot.screen);
    if (["baseline", "enhanced"].includes(snapshot.mode)) setMode(snapshot.mode);
    if (["factcheck", "hatespeech"].includes(snapshot.reportTab)) setReportTab(snapshot.reportTab);
    if (["light", "dark"].includes(snapshot.theme) && snapshot.theme !== getTheme()) setTheme(snapshot.theme);
    if (["en-US", "ur-PK", "auto", "mixed"].includes(snapshot.audioLang)) setAudioLang(snapshot.audioLang);
    if (typeof snapshot.audioStatus === "string") setAudioStatus(snapshot.audioStatus);
    setComparison(snapshot.comparison || null);
    if (snapshot.trace && typeof snapshot.trace === "object") setTrace(snapshot.trace);
    if (["live", "offline"].includes(snapshot.traceMode)) setTraceMode(snapshot.traceMode);
    setTraceReceived(!!snapshot.traceReceived);
    if (Number.isInteger(snapshot.stageIndex)) setStageIndex(snapshot.stageIndex);
    setPendingRetry(!!snapshot.pendingRetry);
    setPendingWikipedia(!!snapshot.pendingWikipedia);
    if (Number.isInteger(snapshot.pendingCorefCount)) setPendingCorefCount(snapshot.pendingCorefCount);
  }, []);

  const setWorkspaceInUrl = (id) => {
    try {
      const url = new URL(window.location.href);
      if (id) url.searchParams.set("workspace", id);
      else url.searchParams.delete("workspace");
      window.history.replaceState({}, "", url);
    } catch { /* Keep the current page usable if URL updates are unavailable. */ }
  };

  const createWorkspace = async () => {
    const response = await fetch(`${API_BASE}/api/workspaces`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ state: workspaceSnapshot() }),
    });
    if (!response.ok) throw new Error("FactLens API is unreachable. Make sure the backend is running and reachable from both devices.");
    const data = await response.json();
    highestWorkspaceRevisionRef.current = data.revision || 0;
    setWorkspaceId(data.workspace_id);
    setWorkspaceInUrl(data.workspace_id);
    try { window.localStorage.setItem(SHARED_WORKSPACE_STORAGE_KEY, data.workspace_id); } catch { /* Link remains usable. */ }
    setWorkspaceStatus("connected");
  };

  const joinWorkspace = async (input) => {
    let id = input.trim();
    try {
      if (id.includes("/") || id.includes("?")) {
        const url = new URL(id, window.location.origin);
        id = url.searchParams.get("workspace") || url.pathname.split("/").filter(Boolean).at(-1) || "";
      }
    } catch { /* Treat it as a room code below. */ }
    id = id.replace(/^workspace=/, "").trim();
    if (!/^[a-f\d]{32}$/i.test(id)) throw new Error("Paste a FactLens join link or its 32 character workspace code.");
    const response = await fetch(`${API_BASE}/api/workspaces/${encodeURIComponent(id)}`);
    if (!response.ok) throw new Error(response.status === 404 ? "That workspace has expired or the backend was restarted." : "Could not reach the FactLens API from this device.");
    const data = await response.json();
    highestWorkspaceRevisionRef.current = data.revision || 0;
    applyWorkspaceSnapshot(data.state);
    setWorkspaceId(id);
    setWorkspaceInUrl(id);
    try { window.localStorage.setItem(SHARED_WORKSPACE_STORAGE_KEY, id); } catch { /* URL keeps the join link. */ }
    setWorkspaceStatus("connected");
  };

  const disconnectWorkspace = () => {
    setWorkspaceId("");
    setWorkspaceStatus("disconnected");
    setWorkspaceInUrl("");
    try { window.localStorage.removeItem(SHARED_WORKSPACE_STORAGE_KEY); } catch { /* Ignore unavailable storage. */ }
  };

  useEffect(() => {
    if (!workspaceId) return undefined;
    let active = true;
    const connect = async () => {
      try {
        const response = await fetch(`${API_BASE}/api/workspaces/${encodeURIComponent(workspaceId)}`);
        if (!response.ok) throw new Error("Workspace unavailable");
        const snapshot = await response.json();
        if (!active) return;
        highestWorkspaceRevisionRef.current = snapshot.revision || 0;
        applyWorkspaceSnapshot(snapshot.state);
        setWorkspaceStatus("connected");
        const source = new EventSource(`${API_BASE}/api/workspaces/${encodeURIComponent(workspaceId)}/events?after=${snapshot.revision}`);
        source.addEventListener("state", (event) => {
          try {
            const update = JSON.parse(event.data);
            if ((update.revision || 0) <= highestWorkspaceRevisionRef.current) return;
            highestWorkspaceRevisionRef.current = update.revision;
            if (update.client_id === workspaceClientId.current) return;
            applyWorkspaceSnapshot(update.state);
          } catch { /* Ignore a malformed event and keep the stream alive. */ }
        });
        source.onerror = () => { if (active) setWorkspaceStatus("reconnecting"); };
        source.onopen = () => { if (active) setWorkspaceStatus("connected"); };
        const poll = window.setInterval(async () => {
          try {
            const latestResponse = await fetch(`${API_BASE}/api/workspaces/${encodeURIComponent(workspaceId)}`, { cache: "no-store" });
            if (!latestResponse.ok) return;
            const latest = await latestResponse.json();
            if (active) setWorkspaceStatus("connected");
            if ((latest.revision || 0) <= highestWorkspaceRevisionRef.current) return;
            highestWorkspaceRevisionRef.current = latest.revision;
            applyWorkspaceSnapshot(latest.state);
          } catch { if (active) setWorkspaceStatus("reconnecting"); }
        }, 1200);
        return () => { source.close(); window.clearInterval(poll); };
      } catch {
        if (active) setWorkspaceStatus("unavailable");
      }
    };
    let closeStream;
    connect().then((close) => { closeStream = close; });
    return () => { active = false; closeStream?.(); };
  }, [workspaceId, applyWorkspaceSnapshot]);

  const workspacePayload = JSON.stringify(workspaceSnapshot());
  useEffect(() => {
    if (!workspaceId || workspaceStatus !== "connected") return undefined;
    if (skipWorkspacePublishRef.current) { skipWorkspacePublishRef.current = false; return undefined; }
    if (lastWorkspacePayloadRef.current === workspacePayload) return undefined;
    const timer = window.setTimeout(() => {
      lastWorkspacePayloadRef.current = workspacePayload;
      fetch(`${API_BASE}/api/workspaces/${encodeURIComponent(workspaceId)}`, {
        method: "PUT", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state: JSON.parse(workspacePayload), client_id: workspaceClientId.current }),
      }).then(async (response) => {
        if (!response.ok) throw new Error("Workspace update failed");
        const update = await response.json();
        highestWorkspaceRevisionRef.current = Math.max(highestWorkspaceRevisionRef.current, update.revision || 0);
      }).catch(() => { lastWorkspacePayloadRef.current = ""; setWorkspaceStatus("reconnecting"); });
    }, 220);
    return () => window.clearTimeout(timer);
  }, [workspaceId, workspaceStatus, workspacePayload]);

  useEffect(() => {
    if (!shake) return;
    const t = setTimeout(() => setShake(0), 500);
    return () => clearTimeout(t);
  }, [shake]);

  return (
    <div style={{ fontFamily: BODY }}>
      <div key={screen} className={`fl-scene-frame fl-scene-${screen}`}>
        {screen === "loading" && traceMode === "live" && <LiveTraceScreen trace={trace} receivedAny={traceReceived} inputText={analyzedText} />}
        {screen === "loading" && traceMode === "offline" && <LoadingScreen stageIndex={stageIndex} usedRetry={pendingRetry} usedWikipediaFallback={pendingWikipedia} corefCount={pendingCorefCount} analyzedText={analyzedText} />}
        {screen === "results" && results && <ResultsScreen key={`${activeSavedCaseId || "current"}-${openedCaseRevision}`} originalText={analyzedText} results={results} onReset={reset} onCopied={(message = "Report copied") => setToast(message)} comparison={comparison} compareBusy={compareBusy} onCompare={compareModes} onSaveCase={saveCurrentCase} isSaved={!!activeSavedCaseId} onOpenCases={() => setCasesOpen(true)} onReviewFeedback={updateReviewFeedback} activeReportTab={reportTab} onReportTabChange={setReportTab} />}
        {screen === "input" && <InputScreen text={text} setText={setText} onAnalyze={runAnalysis} shakeKey={shake} onOpenLive={() => { transitionScreen("live"); window.scrollTo(0, 0); }} mode={mode} setMode={setMode} onOpenCases={() => setCasesOpen(true)} caseCount={savedCases.length} audioLang={audioLang} setAudioLang={setAudioLang} audioStatus={audioStatus} setAudioStatus={setAudioStatus} />}
        {screen === "live" && <LiveFactCheck CursorPixelGrid={CursorPixelGrid} onBack={() => { transitionScreen("input"); window.scrollTo(0, 0); }} />}
      </div>
      <FactLensPreloader />
      <SharedWorkspace workspaceId={workspaceId} status={workspaceStatus} onCreate={createWorkspace} onJoin={joinWorkspace} onDisconnect={disconnectWorkspace} />
      {casesOpen && <SavedCasesDialog cases={savedCases} onClose={() => setCasesOpen(false)} onOpen={openSavedCase} onDelete={deleteSavedCase} onTogglePin={toggleSavedCasePin} onUpdateTags={updateSavedCaseTags} onExport={exportSavedCases} onImport={importSavedCases} currentText={screen === "results" ? analyzedText : null} currentResults={screen === "results" ? results : null} onCompare={compareSavedCase} />}
      {historyComparison && <HistoryComparisonDialog savedCase={historyComparison.savedCase} currentResult={historyComparison.currentResult} onClose={() => setHistoryComparison(null)} />}
      {toast && <Toast message={toast} onDone={() => setToast(null)} />}
    </div>
  );
}
