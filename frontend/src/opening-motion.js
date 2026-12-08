export function openingProgress(sectionTop, sectionHeight, stickyHeight, stickyTop) {
  return Math.max(0, Math.min(1, (stickyTop - sectionTop) / Math.max(1, sectionHeight - stickyHeight)));
}

export function openingCameraDistance(aspect, progress, reduced = false) {
  const start = aspect < 1 ? 15 : 10;
  return reduced ? start : start + (1.4 - start) * Math.max(0, Math.min(1, progress));
}
