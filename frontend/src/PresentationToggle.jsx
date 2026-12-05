import { useEffect, useState } from "react";
import { MonitorPlay } from "lucide-react";

const KEY = "factlens-presentation-mode";

function savedMode() {
  try { return localStorage.getItem(KEY) === "on"; } catch { return false; }
}

export default function PresentationToggle() {
  const [active, setActive] = useState(savedMode);

  useEffect(() => {
    if (active) document.documentElement.dataset.presentation = "on";
    else delete document.documentElement.dataset.presentation;
  }, [active]);

  const toggle = () => {
    setActive((current) => {
      const next = !current;
      try { localStorage.setItem(KEY, next ? "on" : "off"); } catch { /* Keep the setting for this page view. */ }
      return next;
    });
  };

  return (
    <button
      type="button"
      className={`fl-presentation-toggle ${active ? "is-active" : ""}`}
      onClick={toggle}
      aria-pressed={active}
      aria-label={active ? "Exit presentation mode" : "Enter presentation mode"}
      title={active ? "Exit presentation mode" : "Enter presentation mode"}
    >
      <MonitorPlay aria-hidden="true" />
      <span>{active ? "Exit present" : "Present"}</span>
    </button>
  );
}
