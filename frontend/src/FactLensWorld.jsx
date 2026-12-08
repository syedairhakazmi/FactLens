import { useEffect, useRef } from "react";
import * as THREE from "three";
import { useTheme } from "./theme.js";
import { openingCameraDistance, openingProgress } from "./opening-motion.js";

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));

export default function FactLensWorld({ step = 0, opening = false }) {
  const theme = useTheme();
  const hostRef = useRef(null);
  const worldRef = useRef(null);

  useEffect(() => {
    const host = hostRef.current;
    if (!host) return undefined;
    const palette = getComputedStyle(host);
    const swatch = document.createElement("canvas").getContext("2d", { willReadFrequently: true });
    const color = (token, fallback) => {
      if (!swatch) return new THREE.Color(fallback);
      swatch.clearRect(0, 0, 1, 1);
      swatch.fillStyle = palette.getPropertyValue(token).trim() || fallback;
      swatch.fillRect(0, 0, 1, 1);
      const [r, g, b] = swatch.getImageData(0, 0, 1, 1).data;
      return new THREE.Color().setRGB(r / 255, g / 255, b / 255, THREE.SRGBColorSpace);
    };

    let renderer;
    try {
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: "high-performance" });
    } catch {
      host.dataset.webgl = "unavailable";
      return undefined;
    }

    const scene = new THREE.Scene();
    scene.fog = new THREE.FogExp2("#07100b", 0.055);
    const camera = new THREE.PerspectiveCamera(37, 1, 0.1, 100);
    camera.position.set(0, 0, 8.8);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.7));
    renderer.setClearColor(0x000000, 0);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.12;
    renderer.domElement.className = "fl-world-webgl-canvas";
    renderer.domElement.setAttribute("aria-hidden", "true");
    host.appendChild(renderer.domElement);

    const sceneRoot = new THREE.Group();
    scene.add(sceneRoot);
    const lens = new THREE.Group();
    lens.rotation.set(0.13, -0.16, 0.04);
    sceneRoot.add(lens);

    scene.add(new THREE.AmbientLight(0x9bbda2, 1.1));
    const keyLight = new THREE.PointLight(0xd8f5dc, 170, 14, 1.6);
    keyLight.position.set(-3.2, 4.2, 4.5);
    scene.add(keyLight);
    const warmLight = new THREE.PointLight(0xe7bd67, 95, 12, 1.8);
    warmLight.position.set(4.3, -2.5, 2.7);
    scene.add(warmLight);
    const rimLight = new THREE.PointLight(0x76bd91, 120, 12, 1.6);
    rimLight.position.set(0.4, 1.5, -2.2);
    scene.add(rimLight);

    const rimMaterial = new THREE.MeshStandardMaterial({ color: 0x90ae99, metalness: 0.93, roughness: 0.19 });
    const brightRim = new THREE.MeshStandardMaterial({ color: 0xd4e5d6, metalness: 0.8, roughness: 0.13, emissive: 0x193324, emissiveIntensity: 0.45 });
    const darkRim = new THREE.MeshStandardMaterial({ color: 0x1c3025, metalness: 0.88, roughness: 0.24 });
    const glassMaterial = new THREE.MeshPhysicalMaterial({ color: 0xa8d9b5, metalness: 0.08, roughness: 0.08, transmission: 0.48, thickness: 0.72, ior: 1.22, transparent: true, opacity: 0.58, clearcoat: 1, clearcoatRoughness: 0.08, side: THREE.DoubleSide, emissive: 0x163322, emissiveIntensity: 0.22 });

    const glass = new THREE.Mesh(new THREE.SphereGeometry(1.34, 72, 56), glassMaterial);
    glass.scale.z = 0.16;
    glass.position.z = 0.02;
    lens.add(glass);
    const innerGlass = new THREE.Mesh(new THREE.CircleGeometry(1.27, 96), new THREE.MeshPhysicalMaterial({ color: 0xc9e7d0, transparent: true, opacity: 0.11, roughness: 0.09, metalness: 0.18, side: THREE.DoubleSide, emissive: 0x183b28, emissiveIntensity: 0.35 }));
    innerGlass.position.z = 0.27;
    lens.add(innerGlass);
    const mainRim = new THREE.Mesh(new THREE.TorusGeometry(1.4, 0.095, 24, 160), rimMaterial);
    mainRim.position.z = 0.31;
    lens.add(mainRim);
    const innerRim = new THREE.Mesh(new THREE.TorusGeometry(1.29, 0.018, 10, 144), brightRim);
    innerRim.position.z = 0.33;
    lens.add(innerRim);
    const outerRim = new THREE.Mesh(new THREE.TorusGeometry(1.53, 0.016, 8, 144), darkRim);
    outerRim.position.z = 0.13;
    lens.add(outerRim);
    const lensHighlight = new THREE.Mesh(new THREE.TorusGeometry(1.45, 0.01, 8, 144, Math.PI * 0.7), new THREE.MeshBasicMaterial({ color: 0xf0fff2, transparent: true, opacity: 0.82 }));
    lensHighlight.position.z = 0.38;
    lensHighlight.rotation.z = 0.52;
    lens.add(lensHighlight);

    const grip = new THREE.Group();
    grip.position.set(1.34, -1.27, -0.08);
    grip.rotation.z = -Math.PI * 0.25;
    grip.rotation.x = -0.12;
    const gripBody = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.18, 2.05, 32, 1, false), darkRim);
    gripBody.position.y = -0.92;
    grip.add(gripBody);
    const gripCollar = new THREE.Mesh(new THREE.TorusGeometry(0.17, 0.032, 12, 40), brightRim);
    gripCollar.rotation.x = Math.PI / 2;
    gripCollar.position.y = -0.12;
    grip.add(gripCollar);
    const gripEnd = new THREE.Mesh(new THREE.SphereGeometry(0.13, 20, 16), rimMaterial);
    gripEnd.scale.y = 1.5;
    gripEnd.position.y = -1.95;
    grip.add(gripEnd);
    lens.add(grip);

    const orbitMaterials = [
      new THREE.MeshBasicMaterial({ color: 0x88d5a3, transparent: true, opacity: 0.34 }),
      new THREE.MeshBasicMaterial({ color: 0xd7b65f, transparent: true, opacity: 0.29 }),
      new THREE.MeshBasicMaterial({ color: 0xe17f67, transparent: true, opacity: 0.24 }),
    ];
    const orbitA = new THREE.Mesh(new THREE.TorusGeometry(2.05, 0.009, 6, 180), orbitMaterials[0]);
    orbitA.scale.set(1.3, 0.68, 1);
    orbitA.rotation.set(0.92, 0.1, -0.28);
    sceneRoot.add(orbitA);
    const orbitB = new THREE.Mesh(new THREE.TorusGeometry(2.65, 0.008, 6, 180), orbitMaterials[1]);
    orbitB.scale.set(0.92, 0.59, 1);
    orbitB.rotation.set(1.05, -0.38, 0.42);
    sceneRoot.add(orbitB);
    const orbitC = new THREE.Mesh(new THREE.TorusGeometry(3.05, 0.006, 6, 180), orbitMaterials[2]);
    orbitC.scale.set(0.72, 0.52, 1);
    orbitC.rotation.set(0.55, 0.84, -0.18);
    sceneRoot.add(orbitC);

    const nodeColors = [0x94d8a7, 0xe6c46d, 0xe4846d, 0x9bc4d2];
    const nodePositions = [
      new THREE.Vector3(-2.65, 1.16, 0.32),
      new THREE.Vector3(2.58, 1.4, -0.18),
      new THREE.Vector3(2.56, -1.42, 0.4),
      new THREE.Vector3(-2.54, -1.58, -0.25),
    ];
    const evidenceNodes = nodePositions.map((position, index) => {
      const group = new THREE.Group();
      group.position.copy(position);
      const color = nodeColors[index];
      const orb = new THREE.Mesh(new THREE.SphereGeometry(index === 0 ? 0.095 : 0.075, 20, 16), new THREE.MeshStandardMaterial({ color, emissive: color, emissiveIntensity: 1.45, roughness: 0.24, metalness: 0.26 }));
      const halo = new THREE.Mesh(new THREE.TorusGeometry(index === 0 ? 0.17 : 0.14, 0.012, 8, 48), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.8 }));
      group.add(orb, halo);
      group.userData.evidenceNode = true;
      sceneRoot.add(group);
      const curve = new THREE.CatmullRomCurve3([position.clone(), position.clone().lerp(new THREE.Vector3(0, 0, 0), 0.55).add(new THREE.Vector3(0, 0, 0.35)), new THREE.Vector3(0, 0, 0.18)]);
      const filament = new THREE.Mesh(new THREE.TubeGeometry(curve, 56, 0.006, 5, false), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.28 }));
      sceneRoot.add(filament);
      return { group, orb, halo, filament };
    });

    const shardMaterials = [
      new THREE.MeshStandardMaterial({ color: 0xb9d2be, metalness: 0.48, roughness: 0.24, transparent: true, opacity: 0.66, emissive: 0x1b3e2a, emissiveIntensity: 0.35, flatShading: true }),
      new THREE.MeshStandardMaterial({ color: 0xd4b567, metalness: 0.55, roughness: 0.25, transparent: true, opacity: 0.68, emissive: 0x382c10, emissiveIntensity: 0.24, flatShading: true }),
    ];
    const shards = [];
    for (let index = 0; index < 13; index += 1) {
      const shard = new THREE.Mesh(new THREE.IcosahedronGeometry(0.07 + (index % 4) * 0.025, 0), shardMaterials[index % 2]);
      const angle = (index / 13) * Math.PI * 2;
      shard.position.set(Math.cos(angle) * (2.2 + (index % 3) * 0.48), Math.sin(angle) * (1.7 + (index % 2) * 0.54), -0.25 + (index % 4) * 0.18);
      shard.rotation.set(index * 0.73, index * 0.48, index * 0.31);
      shard.userData.phase = index * 0.76;
      sceneRoot.add(shard);
      shards.push(shard);
    }

    const dustPositions = new Float32Array(190 * 3);
    for (let index = 0; index < dustPositions.length; index += 3) {
      dustPositions[index] = (Math.random() - 0.5) * 10;
      dustPositions[index + 1] = (Math.random() - 0.5) * 7;
      dustPositions[index + 2] = -2.2 - Math.random() * 4;
    }
    const dustGeometry = new THREE.BufferGeometry();
    dustGeometry.setAttribute("position", new THREE.BufferAttribute(dustPositions, 3));
    const dust = new THREE.Points(dustGeometry, new THREE.PointsMaterial({ color: 0xb1d5bb, size: 0.014, transparent: true, opacity: 0.6, sizeAttenuation: true }));
    scene.add(dust);

    const floor = new THREE.Mesh(new THREE.CircleGeometry(5.8, 96), new THREE.MeshStandardMaterial({ color: 0x0d1711, metalness: 0.38, roughness: 0.3, transparent: true, opacity: 0.58, side: THREE.DoubleSide }));
    floor.rotation.x = -Math.PI / 2;
    floor.position.set(0, -3.25, -0.8);
    floor.scale.set(1.45, 0.62, 1);
    scene.add(floor);

    if (opening) {
      scene.fog = null;
      orbitA.visible = orbitB.visible = orbitC.visible = floor.visible = false;
      evidenceNodes.forEach(({ group, filament }) => { group.visible = filament.visible = false; });
      shards.forEach((shard) => { shard.visible = false; });
      glassMaterial.opacity = 0.2;
      glassMaterial.transmission = 0;
      glassMaterial.roughness = 0.12;
      rimMaterial.color.set(0xd1d8d4);
      brightRim.color.set(0xf0f3f0);
      keyLight.color.set(0xffffff);
      warmLight.color.set(0xdde7e3);
      rimLight.intensity = 45;
      keyLight.intensity = 220;
      lens.position.y = 0.25;
      grip.rotation.z = Math.PI * 0.25;
    }

    if (theme === "light") {
      scene.fog = opening ? null : new THREE.FogExp2(color("--fl-world-dark", "#3c291f"), 0.055);
      scene.traverse((object) => {
        if (object.isLight) object.color.copy(color("--fl-world-highlight", "#fffaf2"));
        const materials = Array.isArray(object.material) ? object.material : [object.material];
        materials.forEach((material) => {
          if (!material) return;
          material.color?.copy(color("--fl-world-metal", "#876242"));
          material.emissive?.copy(color("--fl-world-dark", "#3c291f"));
        });
      });
      rimMaterial.color.copy(color("--fl-world-metal", "#876242"));
      brightRim.color.copy(color("--fl-world-highlight", "#fffaf2"));
      darkRim.color.copy(color("--fl-world-dark", "#3c291f"));
      glassMaterial.color.copy(color("--fl-world-glass", "#d9c4a5"));
      innerGlass.material.color.copy(color("--fl-world-glass", "#d9c4a5"));
      lensHighlight.material.color.copy(color("--fl-world-highlight", "#fffaf2"));
      floor.material.color.copy(color("--fl-world-dark", "#3c291f"));
    }

    const pointerTarget = new THREE.Vector2();
    const pointerCurrent = new THREE.Vector2();
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let scrollProgress = 0;
    let raf = 0;
    let visible = true;
    let lastTime = 0;
    const updateScroll = () => {
      const rect = host.getBoundingClientRect();
      const openingSection = opening ? host.closest(".fl-opening-scene") : null;
      const sticky = openingSection?.querySelector(".fl-opening-sticky");
      scrollProgress = openingSection && sticky
        ? openingProgress(openingSection.getBoundingClientRect().top, openingSection.offsetHeight, sticky.clientHeight, Number.parseFloat(getComputedStyle(sticky).top) || 0)
        : clamp((window.innerHeight - rect.top) / (window.innerHeight + rect.height), 0, 1);
    };
    const onPointerMove = (event) => {
      const rect = host.getBoundingClientRect();
      pointerTarget.set(((event.clientX - rect.left) / rect.width - 0.5) * 2, ((event.clientY - rect.top) / rect.height - 0.5) * 2);
    };
    const onPointerLeave = () => pointerTarget.set(0, 0);
    const resize = () => {
      const width = Math.max(1, host.clientWidth);
      const height = Math.max(1, host.clientHeight);
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(host);
    const visibility = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; });
    visibility.observe(host);
    window.addEventListener("scroll", updateScroll, { passive: true });
    window.addEventListener("resize", updateScroll, { passive: true });
    host.addEventListener("pointermove", onPointerMove, { passive: true });
    host.addEventListener("pointerleave", onPointerLeave);
    resize();
    updateScroll();

    const animate = (time) => {
      raf = window.requestAnimationFrame(animate);
      if (!visible) return;
      const elapsed = time * 0.001;
      const delta = Math.min(0.05, (time - lastTime) * 0.001 || 0.016);
      lastTime = time;
      const movement = reduceMotion ? 0 : 1;
      pointerCurrent.lerp(pointerTarget, 1 - Math.exp(-delta * 2.5));
      sceneRoot.rotation.y += ((pointerCurrent.x * 0.13 + scrollProgress * 0.1) - sceneRoot.rotation.y) * 0.04 * movement;
      sceneRoot.rotation.x += ((-pointerCurrent.y * 0.075 + Math.sin(elapsed * 0.16) * 0.018) - sceneRoot.rotation.x) * 0.035 * movement;
      lens.rotation.y = 0.18 + pointerCurrent.x * 0.09 + Math.sin(elapsed * 0.22) * 0.035 * movement;
      lens.rotation.x = 0.13 - pointerCurrent.y * 0.055;
      camera.position.x += (pointerCurrent.x * 0.34 - camera.position.x) * 0.028;
      camera.position.y += (-pointerCurrent.y * 0.22 - camera.position.y) * 0.028;
      const zoom = opening ? openingCameraDistance(camera.aspect, scrollProgress, reduceMotion) : (reduceMotion ? 8.8 : 8.8 - Math.sin(scrollProgress * Math.PI) * 1.12);
      camera.position.z += (zoom - camera.position.z) * (opening ? 1 - Math.exp(-delta * 9) : 0.03);
      camera.lookAt(0, 0, 0);
      orbitA.rotation.z += 0.0015 * movement;
      orbitB.rotation.z -= 0.0011 * movement;
      orbitC.rotation.y += 0.0009 * movement;
      evidenceNodes.forEach(({ group, orb, halo }, index) => {
        const pulse = 1 + Math.sin(elapsed * 1.4 + index * 1.7) * 0.12 * movement;
        group.position.z = nodePositions[index].z + Math.sin(elapsed * 0.7 + index) * 0.08 * movement;
        orb.scale.setScalar(pulse);
        halo.rotation.z += 0.004 * movement;
      });
      shards.forEach((shard) => {
        const phase = shard.userData.phase;
        shard.rotation.x += 0.0014 * movement;
        shard.rotation.y += 0.0019 * movement;
        shard.position.y += Math.sin(elapsed * 0.45 + phase) * 0.0006 * movement;
        shard.position.z = -0.25 + Math.sin(elapsed * 0.6 + phase) * 0.16 * movement;
      });
      dust.rotation.y = elapsed * 0.008 * movement;
      renderer.render(scene, camera);
    };
    raf = window.requestAnimationFrame(animate);
    worldRef.current = { renderer, scene, observer, visibility, evidenceNodes };

    return () => {
      window.cancelAnimationFrame(raf);
      observer.disconnect();
      visibility.disconnect();
      window.removeEventListener("scroll", updateScroll);
      window.removeEventListener("resize", updateScroll);
      host.removeEventListener("pointermove", onPointerMove);
      host.removeEventListener("pointerleave", onPointerLeave);
      scene.traverse((object) => {
        object.geometry?.dispose();
        if (Array.isArray(object.material)) object.material.forEach((material) => material.dispose());
        else object.material?.dispose();
      });
      renderer.dispose();
      renderer.domElement.remove();
      worldRef.current = null;
    };
  }, [opening, theme]);

  useEffect(() => {
    const world = worldRef.current;
    if (!world) return;
    const strength = step >= 4 ? 1.25 : 0.8 + step * 0.12;
    world.evidenceNodes.forEach(({ orb }, index) => {
      orb.material.emissiveIntensity = strength + index * 0.04;
    });
  }, [step]);

  return <div ref={hostRef} className={opening ? "fl-world-webgl fl-opening-webgl" : "fl-world-webgl"} data-world-step={step} aria-hidden="true" />;
}
