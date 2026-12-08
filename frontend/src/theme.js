import { useSyncExternalStore } from "react";

// ---------------------------------------------------------------------------
// Design tokens.
// Every colour is a CSS variable, defined once per theme in index.css, so any
// inline style that reads C.something follows the active theme instantly and
// without re-rendering React. (This file is shared by App.jsx and
// LiveFactCheck.jsx, so the two no longer need their own copies of the palette.)
// ---------------------------------------------------------------------------

export const C = {
  paper: "var(--fl-paper)",
  paperRaised: "var(--fl-paper-raised)",
  paperSoft: "var(--fl-paper-soft)",
  paperDeep: "var(--fl-paper-deep)",
  line: "var(--fl-line)",
  lineStrong: "var(--fl-line-strong)",
  lineOuter: "var(--fl-line-outer)",
  ink: "var(--fl-ink)",
  inkSoft: "var(--fl-ink-soft)",
  inkFaint: "var(--fl-ink-faint)",
  brand: "var(--fl-brand)",
  brandDeep: "var(--fl-brand-deep)",
  brandSoft: "var(--fl-brand-soft)",
  brandInk: "var(--fl-brand-ink)",
  onBrand: "var(--fl-on-brand)",
  highlight: "var(--fl-warn)",
  highlightSoft: "var(--fl-warn-soft)",
  supported: "var(--fl-supported)",
  supportedSoft: "var(--fl-supported-soft)",
  refuted: "var(--fl-refuted)",
  refutedSoft: "var(--fl-refuted-soft)",
  info: "var(--fl-info)",
  infoSoft: "var(--fl-info-soft)",
  opinion: "var(--fl-opinion)",
  opinionSoft: "var(--fl-opinion-soft)",
  warn: "var(--fl-warn)",
  warnSoft: "var(--fl-warn-soft)",
  mixed: "var(--fl-mixed)",
  mixedSoft: "var(--fl-mixed-soft)",
  shadow: "var(--fl-shadow)",
  shadowLg: "var(--fl-shadow-lg)",
};

// Fonts are self-hosted through @fontsource (see index.css), so the app also looks right offline.
// Noto Nastaliq Urdu sits second in each stack: the browser falls back to it per glyph, so Urdu text is set
// in Nastaliq automatically, including mixed Urdu / English lines and dir="auto" elements.
export const DISPLAY = '"Bricolage Grotesque Variable", "Geist Variable", "Noto Nastaliq Urdu Variable", system-ui, sans-serif';
export const BODY = '"Geist Variable", "Noto Nastaliq Urdu Variable", system-ui, "Segoe UI", sans-serif';
export const MONO = '"Geist Mono Variable", "Noto Nastaliq Urdu Variable", ui-monospace, SFMono-Regular, Menlo, monospace';

// ---------------------------------------------------------------------------
// Theme state: "light" | "dark", stored on <html data-theme>.
// index.html sets it before first paint (saved choice, else the OS setting) so there is no flash;
// this module keeps React in sync and follows the OS setting until the user picks a theme.
// ---------------------------------------------------------------------------

const STORAGE_KEY = "factlens-theme";
const listeners = new Set();
let switchTimer;

const isBrowser = typeof window !== "undefined" && typeof document !== "undefined";
const root = isBrowser ? document.documentElement : null;

function readStored() {
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    return value === "light" || value === "dark" ? value : null;
  } catch {
    return null;
  }
}

const systemTheme = () => (window.matchMedia?.("(prefers-color-scheme: dark)").matches ? "dark" : "light");

export const getTheme = () => (root?.dataset.theme === "dark" ? "dark" : "light");

function apply(theme, animate) {
  if (animate) {
    // a short-lived class lets colours cross-fade; it is removed again so normal interactions stay snappy
    root.classList.add("fl-theme-switching");
    clearTimeout(switchTimer);
    switchTimer = setTimeout(() => root.classList.remove("fl-theme-switching"), 350);
  }
  root.dataset.theme = theme;
  const meta = document.querySelector('meta[name="theme-color"]');
  if (meta) meta.setAttribute("content", theme === "dark" ? "#08090A" : "#F5EEE5");
  listeners.forEach((listener) => listener());
}

export function setTheme(theme) {
  try {
    localStorage.setItem(STORAGE_KEY, theme);
  } catch {
    /* private mode: the choice just lasts for this visit */
  }
  apply(theme, true);
}

if (isBrowser) {
  if (!root.dataset.theme) apply(readStored() ?? systemTheme(), false);
  window.matchMedia?.("(prefers-color-scheme: dark)").addEventListener?.("change", (event) => {
    if (!readStored()) apply(event.matches ? "dark" : "light", true);
  });
}

const subscribe = (listener) => {
  listeners.add(listener);
  return () => listeners.delete(listener);
};

export const useTheme = () => useSyncExternalStore(subscribe, getTheme, () => "light");
