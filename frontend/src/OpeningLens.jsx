import { lazy, Suspense, useEffect, useRef } from "react";
import { openingProgress } from "./opening-motion.js";

const FactLensWorld = lazy(() => import("./FactLensWorld.jsx"));

export default function OpeningLens({ children }) {
  const sectionRef = useRef(null);

  useEffect(() => {
    const section = sectionRef.current;
    if (!section) return undefined;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0;
    const update = () => {
      frame = 0;
      const sticky = section.querySelector(".fl-opening-sticky");
      if (!sticky) return;
      const stickyTop = Number.parseFloat(getComputedStyle(sticky).top) || 0;
      const progress = reduced.matches
        ? 0
        : openingProgress(section.getBoundingClientRect().top, section.offsetHeight, sticky.clientHeight, stickyTop);
      section.style.setProperty("--fl-opening-progress", String(progress));
      section.style.setProperty("--fl-opening-copy-opacity", String(Math.max(0, 1 - progress * 4)));
      section.style.setProperty("--fl-opening-copy-y", `${-progress * 100}px`);
    };
    const schedule = () => { if (!frame) frame = requestAnimationFrame(update); };
    update();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    reduced.addEventListener("change", schedule);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      reduced.removeEventListener("change", schedule);
    };
  }, []);

  return (
    <section ref={sectionRef} className="fl-opening-scene">
      <div className="fl-opening-sticky">
        <div className="fl-opening-topline" aria-hidden="true"><span>FACTLENS / EVIDENCE CHAMBER</span><span>EN · اردو</span></div>
        <Suspense fallback={<div className="fl-opening-fallback" aria-hidden="true" />}>
          <FactLensWorld opening />
        </Suspense>
        <div className="fl-opening-copy">{children}</div>
        <div className="fl-opening-bottomline" aria-hidden="true">
          <span>SCROLL TO BRING THE CLAIM INTO FOCUS</span>
          <span className="fl-opening-track"><i /></span>
        </div>
      </div>
    </section>
  );
}
