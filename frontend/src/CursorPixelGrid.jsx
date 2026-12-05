import { useEffect, useRef } from "react";

// Interactive cursor colored pixel grid used as a shared page background.
export default function CursorPixelGrid() {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    const ctx = canvas.getContext("2d");
    if (!ctx) return undefined;
    const CELL = 64;
    const SUB = 8;
    const PALETTE = [
      [132, 169, 140],
      [88, 129, 87],
      [163, 177, 138],
      [82, 183, 136],
      [183, 206, 178],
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
      const color = PALETTE[(Math.abs(gx * 7 + gy * 13) + Math.floor(Math.random() * 2)) % PALETTE.length];
      const mask = [];
      for (let row = 0; row < SUB; row++) {
        for (let col = 0; col < SUB; col++) {
          if (Math.random() > 0.38) mask.push([col, row, Math.random() > 0.78 ? 1 : 0]);
        }
      }
      activeCells.set(key, { gx, gy, life: intensity, color, mask });
    };

    const onMove = (event) => {
      pointer.x = event.clientX;
      pointer.y = event.clientY;
      pointer.active = true;
      const gx = Math.floor(event.clientX / CELL);
      const gy = Math.floor(event.clientY / CELL);
      activateCell(gx, gy, 1);
      const offsets = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [-1, -1]];
      for (const [dx, dy] of offsets) {
        if (Math.random() > 0.42) activateCell(gx + dx, gy + dy, 0.55 + Math.random() * 0.35);
      }
    };
    const onLeave = () => { pointer.active = false; };

    const draw = () => {
      const width = window.innerWidth;
      const height = window.innerHeight;
      ctx.clearRect(0, 0, width, height);

      if (pointer.active) {
        const glow = ctx.createRadialGradient(pointer.x, pointer.y, 0, pointer.x, pointer.y, 240);
        glow.addColorStop(0, "rgba(132, 169, 140, 0.14)");
        glow.addColorStop(0.5, "rgba(88, 129, 87, 0.06)");
        glow.addColorStop(1, "transparent");
        ctx.fillStyle = glow;
        ctx.fillRect(0, 0, width, height);
      }

      const darkTheme = document.documentElement.dataset.theme === "dark";
      ctx.strokeStyle = darkTheme ? "rgba(160, 201, 168, 0.12)" : "rgba(31, 72, 44, 0.17)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (let x = 0; x <= width; x += CELL) {
        ctx.moveTo(x + 0.5, 0);
        ctx.lineTo(x + 0.5, height);
      }
      for (let y = 0; y <= height; y += CELL) {
        ctx.moveTo(0, y + 0.5);
        ctx.lineTo(width, y + 0.5);
      }
      ctx.stroke();

      const subSize = CELL / SUB;
      for (const [key, cell] of activeCells.entries()) {
        cell.life -= 0.022;
        if (cell.life <= 0) {
          activeCells.delete(key);
          continue;
        }
        const x = cell.gx * CELL;
        const y = cell.gy * CELL;
        const [red, green, blue] = cell.color;
        const alpha = cell.life * 0.42;
        ctx.fillStyle = `rgba(${red}, ${green}, ${blue}, ${alpha * 0.45})`;
        ctx.fillRect(x + 1, y + 1, CELL - 2, CELL - 2);
        for (const [col, row, bright] of cell.mask) {
          ctx.fillStyle = bright
            ? `rgba(245, 247, 245, ${cell.life * 0.65})`
            : `rgba(${red}, ${green}, ${blue}, ${cell.life * 0.8})`;
          ctx.fillRect(x + col * subSize + 1, y + row * subSize + 1, subSize - 1.5, subSize - 1.5);
        }
        ctx.strokeStyle = `rgba(${red}, ${green}, ${blue}, ${cell.life * 0.65})`;
        ctx.strokeRect(x + 0.5, y + 0.5, CELL - 1, CELL - 1);
      }
      raf = requestAnimationFrame(draw);
    };

    window.addEventListener("resize", resize);
    window.addEventListener("mousemove", onMove, { passive: true });
    window.addEventListener("mouseleave", onLeave);
    raf = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseleave", onLeave);
    };
  }, []);

  return <canvas ref={canvasRef} className="fixed inset-0 pointer-events-none z-0" aria-hidden="true" />;
}
