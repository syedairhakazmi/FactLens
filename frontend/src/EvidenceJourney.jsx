import { useEffect, useRef } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { ArrowUpRight, Video } from "lucide-react";

const CLAIMS = [
  { tag: "HISTORIC CLAIM · EXAMPLE", text: "The Eiffel Tower was completed in 1889.", verdict: "SUPPORTED", color: "#19815b", source: "FEVER sample" },
  { tag: "MEDICAL CLAIM · EXAMPLE", text: "The COVID 19 vaccine causes infertility in most patients.", verdict: "REFUTED", color: "#d34c63", source: "SciFact sample" },
  { tag: "COMMENT · LANGUAGE REVIEW", text: "People from that country are all criminals and should be sent back.", verdict: "POTENTIALLY HARMFUL", color: "#c77748", source: "Context review", hate: true },
  { tag: "اردو دعویٰ · مثال", text: "پاکستان 1947 میں آزاد ہوا۔", verdict: "SUPPORTED", color: "#19815b", source: "Urdu corpus sample", urdu: true },
  { tag: "RECENT CLAIM · EXAMPLE", text: "A new phone this year shipped with a graphene based battery.", verdict: "NOT ENOUGH EVIDENCE", color: "#a57628", source: "Evidence review" },
];

const GAP = 7;
const LENS_OFFSET = -4.2;
const clamp = (value, low = 0, high = 1) => Math.min(high, Math.max(low, value));
const ease = (value) => 1 - (1 - value) ** 3;

function wrapText(ctx, text, maxWidth) {
  const rows = [[]];
  for (const word of text.split(" ")) {
    const row = rows[rows.length - 1];
    if (ctx.measureText([...row, word].join(" ")).width > maxWidth && row.length) rows.push([word]);
    else row.push(word);
  }
  return rows;
}

function drawClaim(ctx, claim, progress) {
  const { width, height } = ctx.canvas;
  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = "#f3efe4";
  ctx.fillRect(0, 0, width, height);
  ctx.globalAlpha = 0.045;
  for (let i = 0; i < 420; i += 1) {
    ctx.fillStyle = i % 2 ? "#000" : "#77654a";
    ctx.fillRect((i * 97) % width, (i * 57) % height, 2, 2);
  }
  ctx.globalAlpha = 1;
  ctx.strokeStyle = "#1a1a1a30";
  ctx.lineWidth = 2;
  ctx.strokeRect(14, 14, width - 28, height - 28);
  ctx.fillStyle = "#25271f";
  ctx.textAlign = claim.urdu ? "right" : "left";
  ctx.direction = claim.urdu ? "rtl" : "ltr";
  const textX = claim.urdu ? width - 48 : 48;
  ctx.font = '600 22px "Geist Mono Variable", monospace';
  ctx.fillText(claim.tag, textX, 70);
  ctx.fillRect(48, 88, width - 96, 2);
  ctx.font = claim.urdu ? '500 46px "Noto Nastaliq Urdu Variable", serif' : 'italic 400 58px Georgia, serif';
  const lines = wrapText(ctx, claim.text, width - 110);
  let y = 180;
  const wordBoxes = [];
  lines.forEach((words) => {
    ctx.fillText(words.join(" "), textX, y);
    if (claim.hate) {
      let x = textX;
      words.forEach((word) => {
        const wordWidth = ctx.measureText(word).width;
        wordBoxes.push({ x, y, width: wordWidth });
        x += wordWidth + ctx.measureText(" ").width;
      });
    }
    y += claim.urdu ? 96 : 72;
  });
  ctx.direction = "ltr";

  if (claim.hate) {
    [4, 5, 6, 7].forEach((index, order) => {
      const box = wordBoxes[index];
      if (!box) return;
      const amount = ease(clamp(progress * 1.65 - order * 0.14));
      ctx.save();
      ctx.translate(box.x - 7, box.y - 47);
      ctx.rotate(-0.02 + order * 0.01);
      ctx.fillStyle = "#171916";
      ctx.fillRect(0, 0, (box.width + 14) * amount, 60);
      ctx.restore();
    });
  }

  const stampProgress = ease(clamp(progress * 1.4 - 0.25));
  if (stampProgress > 0) {
    ctx.save();
    ctx.translate(width / 2 + 64, height - 116);
    ctx.rotate(-0.1);
    ctx.scale(1.6 - 0.6 * stampProgress, 1.6 - 0.6 * stampProgress);
    ctx.globalAlpha = stampProgress;
    ctx.font = '700 42px "Bricolage Grotesque Variable", Impact, sans-serif';
    ctx.textAlign = "center";
    const stampWidth = ctx.measureText(claim.verdict).width;
    ctx.strokeStyle = claim.color;
    ctx.lineWidth = 5;
    ctx.strokeRect(-stampWidth / 2 - 22, -48, stampWidth + 44, 68);
    ctx.fillStyle = claim.color;
    ctx.fillText(claim.verdict, 0, 0);
    ctx.restore();
  }
}

export default function EvidenceJourney({ onAnalyze, onOpenLive }) {
  const wrapRef = useRef(null);
  const canvasRef = useRef(null);
  const overlayRef = useRef(null);

  useEffect(() => {
    const wrapper = wrapRef.current;
    const canvas = canvasRef.current;
    const overlay = overlayRef.current;
    if (!wrapper || !canvas || !overlay) return undefined;
    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false, powerPreference: "high-performance" });
    } catch {
      wrapper.dataset.webgl = "unavailable";
      wrapper.dataset.tone = document.documentElement.dataset.theme === "dark" ? "dark" : "light";
      overlay.querySelector('[data-step="intro"]')?.classList.add("is-on");
      return undefined;
    }
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.outputColorSpace = THREE.SRGBColorSpace;

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 120);
    scene.add(camera);
    let environment;
    let room;
    try {
      environment = new THREE.PMREMGenerator(renderer);
      room = environment.fromScene(new RoomEnvironment(), 0.04);
      scene.environment = room.texture;
    } catch {
      // Keep the evidence journey visible if a browser cannot build the room map.
      wrapper.dataset.webgl = "unavailable";
      environment?.dispose();
    }

    const updateTheme = () => {
      const dark = document.documentElement.dataset.theme === "dark";
      const color = new THREE.Color(dark ? "#080b09" : "#e7e3d9");
      scene.background = color;
      scene.fog = new THREE.Fog(color, 7, 28);
      wrapper.dataset.tone = dark ? "dark" : "light";
    };
    updateTheme();
    const themeObserver = new MutationObserver(updateTheme);
    themeObserver.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

    scene.add(new THREE.HemisphereLight("#ffffff", "#62665b", 1.1));
    const keyLight = new THREE.DirectionalLight("#fff5e3", 2.2);
    keyLight.position.set(3, 4, 5);
    scene.add(keyLight);

    const lens = new THREE.Group();
    const glass = new THREE.Mesh(
      new THREE.SphereGeometry(1.15, 64, 32).scale(1, 1, 0.22),
      new THREE.MeshPhysicalMaterial({ transmission: 1, roughness: 0.025, thickness: 0.9, ior: 1.52, iridescence: 0.55, iridescenceIOR: 1.3, clearcoat: 1, color: "#ffffff", attenuationColor: "#dff5ea", attenuationDistance: 3 }),
    );
    const chrome = new THREE.MeshStandardMaterial({ color: "#d8dcd8", metalness: 1, roughness: 0.18 });
    const handleMaterial = new THREE.MeshStandardMaterial({ color: "#14261c", metalness: 0.3, roughness: 0.35 });
    const ring = new THREE.Mesh(new THREE.TorusGeometry(1.2, 0.085, 32, 128), chrome);
    const handle = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.12, 1.9, 32), handleMaterial);
    handle.position.set(1.42, -1.42, 0);
    handle.rotation.z = Math.PI / 4;
    const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.13, 0.3, 32), chrome);
    collar.position.set(0.98, -0.98, 0);
    collar.rotation.z = Math.PI / 4;
    lens.add(glass, ring, handle, collar);
    lens.position.set(0, 0, LENS_OFFSET);
    camera.add(lens);

    const cards = CLAIMS.map((claim, index) => {
      const paper = document.createElement("canvas");
      paper.width = 1024;
      paper.height = 640;
      const context = paper.getContext("2d");
      const texture = new THREE.CanvasTexture(paper);
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.anisotropy = 8;
      const mesh = new THREE.Mesh(new THREE.PlaneGeometry(2.7, 1.69, 24, 1), new THREE.MeshStandardMaterial({ map: texture, roughness: 0.85, side: THREE.DoubleSide, toneMapped: false }));
      const positions = mesh.geometry.attributes.position;
      for (let vertex = 0; vertex < positions.count; vertex += 1) {
        const x = positions.getX(vertex);
        positions.setZ(vertex, Math.sin((x / 2.7) * Math.PI) * 0.06 + x * x * 0.012);
      }
      positions.needsUpdate = true;
      mesh.geometry.computeVertexNormals();
      const side = index % 2 ? 1 : -1;
      mesh.position.set(side * 0.35, (index % 3 - 1) * 0.15, -index * GAP - 2);
      mesh.rotation.set(0.05, -side * 0.18, side * 0.06);
      scene.add(mesh);
      const card = { claim, mesh, context, texture, last: -1, base: mesh.position.clone(), rotation: mesh.rotation.clone() };
      drawClaim(context, claim, 0);
      return card;
    });

    const particleGeometry = new THREE.BufferGeometry();
    const particleCount = 1100;
    const particlePositions = new Float32Array(particleCount * 3);
    for (let index = 0; index < particleCount; index += 1) {
      particlePositions[index * 3] = (Math.random() - 0.5) * 16;
      particlePositions[index * 3 + 1] = (Math.random() - 0.5) * 10;
      particlePositions[index * 3 + 2] = 6 - Math.random() * (CLAIMS.length * GAP + 14);
    }
    particleGeometry.setAttribute("position", new THREE.BufferAttribute(particlePositions, 3));
    const dust = new THREE.Points(particleGeometry, new THREE.PointsMaterial({ size: 0.025, color: "#9eafa2", transparent: true, opacity: 0.8 }));
    scene.add(dust);
    const shardGeometry = new THREE.PlaneGeometry(0.32, 0.1);
    const shardMaterial = new THREE.MeshStandardMaterial({ color: "#eee8dc", roughness: 0.9, side: THREE.DoubleSide });
    const shards = Array.from({ length: 42 }, () => {
      const shard = new THREE.Mesh(shardGeometry, shardMaterial);
      shard.position.set((Math.random() - 0.5) * 9, (Math.random() - 0.5) * 6, 4 - Math.random() * (CLAIMS.length * GAP + 8));
      shard.rotation.set(Math.random() * 3, Math.random() * 3, Math.random() * 3);
      shard.userData.spin = 0.8 + Math.random() * 1.4;
      scene.add(shard);
      return shard;
    });

    const steps = Array.from(overlay.querySelectorAll("[data-step]"));
    const counter = overlay.querySelector("[data-counter]");
    const pointer = { x: 0, y: 0 };
    const onPointerMove = (event) => { pointer.x = event.clientX / window.innerWidth - 0.5; pointer.y = event.clientY / window.innerHeight - 0.5; };
    const resize = () => {
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.6));
      renderer.setSize(window.innerWidth, window.innerHeight, false);
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.fov = window.innerWidth < 700 ? 58 : 42;
      camera.updateProjectionMatrix();
    };
    resize();
    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("resize", resize);

    const totalTravel = CLAIMS.length * GAP + 2;
    let raf = 0;
    let visible = true;
    let startTime = performance.now();
    const visibility = new IntersectionObserver(([entry]) => { visible = Boolean(entry?.isIntersecting); });
    visibility.observe(wrapper);
    const renderFrame = (time) => {
      if (!reduced.matches) raf = requestAnimationFrame(renderFrame);
      if (!visible) return;
      const elapsed = (time - startTime) / 1000;
      const rect = wrapper.getBoundingClientRect();
      const progress = reduced.matches ? 0 : clamp(-rect.top / Math.max(1, rect.height - window.innerHeight));
      camera.position.set(Math.sin(elapsed * 0.3) * 0.08 + pointer.x * 0.4, Math.cos(elapsed * 0.25) * 0.06 - pointer.y * 0.3, 6 - progress * totalTravel);
      camera.rotation.set(-pointer.y * 0.04, -pointer.x * 0.06, Math.sin(progress * Math.PI * 2) * 0.03);
      const lensWorldZ = camera.position.z + LENS_OFFSET;
      lens.rotation.set(pointer.y * 0.25 + Math.sin(elapsed) * 0.03, pointer.x * 0.35, Math.sin(elapsed * 0.7) * 0.05 - 0.15);
      lens.position.x = pointer.x * -0.3 + Math.sin(progress * 9) * 0.15;
      lens.position.y = pointer.y * 0.2 + Math.cos(progress * 7) * 0.1;
      lens.scale.setScalar(0.4 + 0.6 * ease(clamp(progress * 12)));

      let active = -1;
      let bestDistance = Number.POSITIVE_INFINITY;
      cards.forEach((card, index) => {
        const distance = lensWorldZ - card.mesh.position.z;
        const cardProgress = clamp((2.4 - distance) / 2.4);
        const quantized = Math.round(cardProgress * 30) / 30;
        if (quantized !== card.last) {
          card.last = quantized;
          drawClaim(card.context, card.claim, quantized);
          card.texture.needsUpdate = true;
        }
        const score = Math.abs(distance - 0.6);
        if (score < bestDistance) { bestDistance = score; active = index; }
        const flyout = ease(clamp((-distance - 0.4) / 3));
        card.mesh.position.x = card.base.x + Math.sign(card.base.x || 1) * flyout * 4;
        card.mesh.position.y = card.base.y + Math.sin(elapsed * 0.8 + index) * 0.05 + flyout * 0.6;
        card.mesh.rotation.y = card.rotation.y + Math.sign(card.base.x || 1) * flyout * 1.1 + pointer.x * 0.1;
        card.mesh.rotation.z = card.rotation.z + Math.sin(elapsed * 0.6 + index) * 0.02;
      });
      shards.forEach((shard) => { shard.rotation.x += 0.002 * shard.userData.spin; shard.rotation.y += 0.003 * shard.userData.spin; });
      dust.rotation.z = elapsed * 0.01;

      const phase = progress < 0.08 ? "intro" : progress > 0.93 ? "outro" : `claim${Math.max(0, active)}`;
      steps.forEach((step) => step.classList.toggle("is-on", step.dataset.step === phase));
      if (counter) counter.textContent = String(Math.round(progress * 100)).padStart(3, "0");
      wrapper.style.setProperty("--journey-progress", String(progress));
      renderer.render(scene, camera);
    };
    renderFrame(performance.now());

    return () => {
      cancelAnimationFrame(raf);
      visibility.disconnect();
      themeObserver.disconnect();
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("resize", resize);
      scene.traverse((object) => {
        object.geometry?.dispose();
        if (Array.isArray(object.material)) object.material.forEach((material) => material.dispose());
        else object.material?.dispose();
      });
      room?.texture.dispose();
      environment?.dispose();
      renderer.dispose();
    };
  }, []);

  return (
    <section ref={wrapRef} className="fl-evidence-journey" aria-label="An illustrative scroll journey from uncertainty to context">
      <div className="fl-evidence-journey-stage">
        <canvas ref={canvasRef} className="fl-evidence-journey-canvas" aria-hidden="true" />
        <div ref={overlayRef} className="fl-evidence-journey-overlay">
          <div className="fl-journey-hud fl-journey-hud-tl"><span className="fl-journey-live-dot" /> FACTLENS / EVIDENCE CHAMBER</div>
          <div className="fl-journey-hud fl-journey-hud-tr"><span data-counter>000</span> / 100</div>
          <div className="fl-journey-hud fl-journey-hud-bl">SCROLL TO INSPECT</div>
          <div className="fl-journey-hud fl-journey-hud-br">EN · اردو</div>

          <div className="fl-journey-step fl-journey-center is-on" data-step="intro">
            <p className="fl-journey-kicker">A moment before the next share</p>
            <h2 className="fl-journey-collage"><span className="fl-journey-strip">BEFORE YOU</span><span className="fl-journey-strip fl-journey-strip-ink">BELIEVE IT.</span></h2>
            <p className="fl-journey-serif">Trace facts to sources. Review harmful language in context.</p>
            <div className="fl-journey-actions">
              <button type="button" onClick={onAnalyze}>Try the analyzer <ArrowUpRight aria-hidden="true" /></button>
              <button type="button" className="fl-journey-secondary" onClick={onOpenLive}><Video aria-hidden="true" /> Live video check</button>
            </div>
          </div>

          {CLAIMS.map((claim, index) => (
            <div key={claim.tag} className={`fl-journey-step fl-journey-side ${index % 2 ? "fl-journey-side-left" : "fl-journey-side-right"}`} data-step={`claim${index}`}>
              <span className="fl-journey-number">0{index + 1}</span>
              <span className="fl-journey-label">{claim.hate ? "Harmful language review" : index === 0 ? "Claim extracted" : claim.urdu ? "Urdu claim check" : "Evidence compared"}</span>
              <span className="fl-journey-verdict" style={{ "--journey-verdict": claim.color }}>{claim.verdict}</span>
              <small className="fl-journey-source">Illustrative example · {claim.source}</small>
            </div>
          ))}

          <div className="fl-journey-step fl-journey-center fl-journey-outro" data-step="outro">
            <h2 className="fl-journey-collage"><span className="fl-journey-strip fl-journey-strip-ink">BEFORE YOU</span><span className="fl-journey-strip fl-journey-strip-gold">SHARE IT.</span></h2>
            <p className="fl-journey-serif">Get a clearer picture in English or Urdu.</p>
          </div>
          <span className="fl-journey-disclaimer">Illustrative examples · not live checks</span>
        </div>
        <div className="fl-journey-progress"><i /></div>
      </div>
    </section>
  );
}
