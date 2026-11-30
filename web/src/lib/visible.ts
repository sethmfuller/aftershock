// Calls `onVisible` once, when `el` is mostly on screen: half of it, or 60% of the viewport's height
// when the element is taller than the screen. Clipping by scrolling panes counts (IntersectionObserver).
// Returns a cleanup function. Without IntersectionObserver it calls straight away.
export function whenMostlyVisible(el: Element, onVisible: () => void): () => void {
  if (typeof IntersectionObserver === 'undefined') { onVisible(); return () => {}; }
  const io = new IntersectionObserver(
    (entries) => {
      const e = entries[entries.length - 1];
      const tall = e.rootBounds ? e.intersectionRect.height >= 0.6 * e.rootBounds.height : false;
      if (e.isIntersecting && (e.intersectionRatio >= 0.5 || tall)) { io.disconnect(); onVisible(); }
    },
    { threshold: [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1] }
  );
  io.observe(el);
  return () => io.disconnect();
}
