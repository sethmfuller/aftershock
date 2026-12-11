<script lang="ts">
  import geo from '#lib/geo.json';
  import type { CountryReaction } from '#lib/types.ts';
  import { fillFor, metricText, pct2, toneFor, type Mode } from '#lib/format.ts';
  import { SMALL_COUNTRIES } from '#lib/layout.ts';
  import { projectLatLon } from '#lib/geo.ts';
  import { valueOf, type Frame } from '#lib/frame.ts';

  let { eventId, countries, frame, label, mode, selected, zoomed, onpick, onzoomout }: {
    eventId: string; countries: CountryReaction[]; frame: Frame; label: string; mode: Mode; selected: string; zoomed: boolean;
    onpick: (code: string, zoom: boolean) => void; onzoomout: () => void;
  } = $props();

  // The globe's outline and a 30-degree grid, drawn in the same projection as the land.
  const path = (pts: [number, number][]) => 'M' + pts.map(([la, lo]) => projectLatLon(la, lo).map((v) => v.toFixed(1)).join(',')).join('L');
  const steps = (a: number, b: number, s: number) => Array.from({ length: Math.round((b - a) / s) + 1 }, (_, i) => a + i * s);
  const SPHERE = path([...steps(-90, 90, 5).map((la): [number, number] => [la, -180]), ...steps(-90, 90, 5).reverse().map((la): [number, number] => [la, 180])]) + 'Z';
  const GRID = [
    ...steps(-150, 150, 30).map((lo) => path(steps(-90, 90, 5).map((la): [number, number] => [la, lo]))),
    ...steps(-60, 60, 30).map((la) => path(steps(-180, 180, 10).map((lo): [number, number] => [la, lo])))
  ].join('');

  type GeoCountry = { d: string; bb: number[]; cen: number[]; name: string };
  const G = geo.c as Record<string, GeoCountry>;
  const value = (c: CountryReaction) => valueOf(frame.get(c.code), mode);
  const text = (c: CountryReaction) => metricText(frame.get(c.code)?.z ?? null, mode, frame.get(c.code)?.move ?? null);
  const byCode = $derived(new Map(countries.map((c) => [c.code, c])));
  // Draw the selected country last so its outline is on top.
  const order = $derived(
    countries.map((c) => c.code).filter((c) => G[c]).sort((a, b) => (a === selected ? 1 : 0) - (b === selected ? 1 : 0))
  );

  const view = $derived.by(() => {
    if (!zoomed || !G[selected]) return { k: 1, tx: 0, ty: 0 };
    const [x0, y0, x1, y1] = G[selected].bb;
    const k = Math.max(1.4, Math.min(9, geo.W / ((x1 - x0) * 2.4), geo.H / ((y1 - y0) * 2.4)));
    return { k, tx: geo.W / 2 - (k * (x0 + x1)) / 2, ty: geo.H / 2 - (k * (y0 + y1)) / 2 };
  });
  let scroller: HTMLElement | undefined = $state();
  // On a phone the map is wider than the screen; a zoom centres the country, so scroll to the middle.
  $effect(() => {
    if (zoomed && scroller) scroller.scrollTo({ left: (scroller.scrollWidth - scroller.clientWidth) / 2, behavior: 'smooth' });
  });
  // Pinch, drag and wheel zoom. `pz` is the visitor's own view; it replaces the automatic country zoom
  // until they pick another country or event, or press "World view".
  type View = { k: number; tx: number; ty: number };
  const MAX_K = 12;
  let pz = $state<View | null>(null);
  const cur = $derived(pz ?? view);
  let gesturing = $state(false);
  let moved = false;
  let svgEl: SVGSVGElement | undefined = $state();
  let innerEl: HTMLElement | undefined = $state();
  const pointers = new Map<number, { x: number; y: number }>();
  $effect(() => { void [selected, zoomed, eventId]; pz = null; });
  const clamp = (v: View): View => {
    const k = Math.min(MAX_K, Math.max(1, v.k));
    return { k, tx: Math.min(0, Math.max(geo.W * (1 - k), v.tx)), ty: Math.min(0, Math.max(geo.H * (1 - k), v.ty)) };
  };
  // Screen point to map (viewBox) coordinates.
  function toBox(x: number, y: number): [number, number] {
    const r = svgEl!.getBoundingClientRect();
    return [((x - r.left) / r.width) * geo.W, ((y - r.top) / r.height) * geo.H];
  }
  // Zoom by `ratio` keeping the map point under (fx, fy) in place, then shift by (dx, dy), all in map units.
  function apply(ratio: number, fx: number, fy: number, dx: number, dy: number) {
    const v = cur;
    const k = Math.min(MAX_K, Math.max(1, v.k * ratio));
    const sx = (fx - v.tx) / v.k, sy = (fy - v.ty) / v.k;
    pz = clamp({ k, tx: fx + dx - sx * k, ty: fy + dy - sy * k });
  }
  function down(e: PointerEvent) {
    pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pointers.size === 1) moved = false;
  }
  function move(e: PointerEvent) {
    const p = pointers.get(e.pointerId);
    if (!p || !svgEl) return;
    const was = [...pointers.values()].map((q) => ({ ...q }));
    p.x = e.clientX; p.y = e.clientY;
    const now = [...pointers.values()];
    if (now.length === 1) {
      if (cur.k <= 1.001 || (!moved && Math.hypot(now[0].x - was[0].x, now[0].y - was[0].y) < 1)) return;
      const r = svgEl.getBoundingClientRect();
      moved = true; gesturing = true;
      apply(1, 0, 0, ((now[0].x - was[0].x) / r.width) * geo.W, ((now[0].y - was[0].y) / r.height) * geo.H);
    } else if (now.length >= 2) {
      const d0 = Math.hypot(was[0].x - was[1].x, was[0].y - was[1].y) || 1;
      const d1 = Math.hypot(now[0].x - now[1].x, now[0].y - now[1].y) || 1;
      const [fx, fy] = toBox((was[0].x + was[1].x) / 2, (was[0].y + was[1].y) / 2);
      const [nx, ny] = toBox((now[0].x + now[1].x) / 2, (now[0].y + now[1].y) / 2);
      moved = true; gesturing = true;
      apply(d1 / d0, fx, fy, nx - fx, ny - fy);
    }
  }
  function up(e: PointerEvent) {
    pointers.delete(e.pointerId);
    if (pointers.size === 0) gesturing = false;
  }
  // A drag or pinch must not also count as a tap on a country.
  function swallowClick(e: MouseEvent) {
    if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; }
  }
  function step(ratio: number) {
    apply(ratio, geo.W / 2, geo.H / 2, 0, 0);
  }
  // Ctrl + wheel (a trackpad pinch sends this) zooms about the pointer; a plain wheel still scrolls the page.
  $effect(() => {
    const el = innerEl;
    if (!el) return;
    const onwheel = (e: WheelEvent) => {
      if (!e.ctrlKey) return;
      e.preventDefault();
      const [fx, fy] = toBox(e.clientX, e.clientY);
      apply(Math.exp(-e.deltaY * 0.01), fx, fy, 0, 0);
    };
    el.addEventListener('wheel', onwheel, { passive: false });
    return () => el.removeEventListener('wheel', onwheel);
  });
  // Name and value of the country under the pointer or keyboard focus.
  let hover = $state('');
  let mapEl: HTMLElement | undefined = $state();
  let hx = $state(0), hy = $state(0), flip = $state(false);
  const hovered = $derived(byCode.get(hover));
  const hcell = $derived(frame.get(hover));
  // The label sits beside the pointer, or beside the shape when it has keyboard focus.
  function place(x: number, y: number) {
    if (!mapEl) return;
    const r = mapEl.getBoundingClientRect();
    hx = x - r.left; hy = y - r.top; flip = hx > r.width - 190;
  }
  function focusOn(code: string, el: Element) {
    hover = code;
    const b = el.getBoundingClientRect();
    place(b.left + b.width / 2, b.top + b.height / 2);
  }
  const selName = $derived(byCode.get(selected)?.name ?? '');
</script>

<div class="map" bind:this={mapEl}>
  <div class="scroll" bind:this={scroller}>
  <!-- svelte-ignore a11y_no_static_element_interactions: gestures are an extra; the +/- buttons and country buttons are the accessible controls -->
  <div
    class="inner" class:pan={cur.k > 1.001} bind:this={innerEl}
    onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={up} onclickcapture={swallowClick}
  >
  <svg bind:this={svgEl} viewBox="0 0 {geo.W} {geo.H}" role="img" aria-label="World map coloured by market reaction">
    <defs>
      <radialGradient id="sea" cx="50%" cy="42%" r="62%">
        <stop offset="0" stop-color="#121826" /><stop offset="1" stop-color="#0a0d14" />
      </radialGradient>
    </defs>
    <g class="scene" class:live={gesturing} style:transform="translate({cur.tx}px, {cur.ty}px) scale({cur.k})">
      <path d={SPHERE} fill="url(#sea)" stroke="rgba(255,255,255,0.10)" stroke-width="1" vector-effect="non-scaling-stroke" />
      <path d={GRID} fill="none" stroke="rgba(255,255,255,0.045)" stroke-width="1" vector-effect="non-scaling-stroke" />
      <path d={geo.rest} fill="#1D2330" stroke="#0B0E15" stroke-width="0.8" vector-effect="non-scaling-stroke" />
      {#each order as code, i (code)}
        {@const c = byCode.get(code)!}
        <path
          class="land" class:sel={code === selected}
          style:--i={i}
          d={G[code].d}
          fill={fillFor(value(c), mode)}
          stroke={code === selected ? '#FFFFFF' : '#0A0D14'}
          stroke-width={code === selected ? 1.8 : 0.8}
          vector-effect="non-scaling-stroke"
          stroke-linejoin="round"
          role="button"
          tabindex="0"
          aria-label="{c.name}, {text(c)}"
          onpointerenter={(e) => { hover = code; place(e.clientX, e.clientY); }}
          onpointermove={(e) => place(e.clientX, e.clientY)}
          onpointerleave={() => (hover = '')}
          onfocus={(e) => focusOn(code, e.currentTarget)}
          onblur={() => (hover = '')}
          onclick={() => onpick(code, true)}
          onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && onpick(code, true)}
        />
      {/each}
    </g>
  </svg>
  {#if cur.k <= 1.001}
    {#each SMALL_COUNTRIES as code}
      {#if G[code] && byCode.get(code)}
        <button
          class="dot" class:on={code === selected}
          style:left="{(G[code].cen[0] / geo.W) * 100}%" style:top="{(G[code].cen[1] / geo.H) * 100}%"
          style:--c={fillFor(value(byCode.get(code)!), mode)}
          aria-label={byCode.get(code)!.name} onclick={() => onpick(code, true)}
        ></button>
      {/if}
    {/each}
  {/if}
  </div>
  </div>
  {#if hovered}
    <div class="hover" class:flip aria-hidden="true" style:left="{hx}px" style:top="{hy}px">
      <span class="hn">{hovered.name}</span>
      <b style:color={toneFor(hcell?.move ?? null)}>{text(hovered)}</b>
      {#if mode === 'z' && hcell?.move != null}<span class="hs">{pct2(hcell.move)}</span>{/if}
    </div>
  {/if}
  <div class="hud">
    <span class="when">{label}</span>
    {#if zoomed}<span class="tag">{selName} <span>company markers need a data source (not built yet)</span></span>{/if}
  </div>
  {#if zoomed || pz}
    <button class="out" onclick={() => { pz = null; if (zoomed) onzoomout(); }}>World view</button>
  {/if}
  <div class="zoom">
    <button aria-label="Zoom in" onclick={() => step(1.6)} disabled={cur.k >= MAX_K}>+</button>
    <button aria-label="Zoom out" onclick={() => step(1 / 1.6)} disabled={cur.k <= 1.001}>−</button>
  </div>
</div>

<style>
  .map { position: relative; background: radial-gradient(ellipse 70% 90% at 50% 40%, rgba(76, 139, 255, 0.07), transparent 70%), var(--page); border: 1px solid var(--line); border-radius: var(--r); overflow: hidden; }
  .scroll { overflow-x: auto; overscroll-behavior-x: contain; }
  .inner { position: relative; aspect-ratio: 1000 / 520; }
  svg { position: absolute; inset: 0; width: 100%; height: 100%; }
  .inner.pan { touch-action: none; cursor: grab; }
  .inner:not(.pan) { touch-action: pan-y; }
  .scene { transform-origin: 0 0; transition: transform 0.9s cubic-bezier(0.2, 0.7, 0.2, 1); }
  .scene.live { transition: none; }
  .land { cursor: pointer; outline: none; transition: fill 0.45s ease, filter 0.2s ease, stroke 0.2s ease; animation: landin 0.7s ease-out both; animation-delay: calc(var(--i) * 22ms + 120ms); }
  @keyframes landin { from { opacity: 0; } }
  .land:hover { filter: brightness(1.28); }
  .land:focus-visible { stroke: #fff; stroke-width: 2; }
  .land.sel { animation: landin 0.7s ease-out both, glow 2.6s ease-in-out 0.8s infinite; }
  @keyframes glow { 0%, 100% { filter: drop-shadow(0 0 2px rgba(255, 255, 255, 0.35)); } 50% { filter: drop-shadow(0 0 9px rgba(255, 255, 255, 0.75)); } }
  .dot { position: absolute; width: 13px; height: 13px; margin: -6.5px 0 0 -6.5px; padding: 0; border-radius: 50%; background: var(--c); border: 1.5px solid rgba(255, 255, 255, 0.85); box-shadow: 0 0 0 3px rgba(10, 13, 20, 0.6); }
  .dot:hover { transform: scale(1.25); }
  .dot.on { border-color: #fff; animation: ping 1.8s ease-out infinite; }
  @keyframes ping { 0% { box-shadow: 0 0 0 0 rgba(255, 255, 255, 0.6); } 100% { box-shadow: 0 0 0 13px rgba(255, 255, 255, 0); } }
  .hover { position: absolute; z-index: 3; pointer-events: none; display: flex; align-items: baseline; gap: 8px; margin: 14px 0 0 14px; padding: 7px 11px; border-radius: 10px; background: rgba(14, 18, 26, 0.94); backdrop-filter: blur(8px); border: 1px solid var(--outline); box-shadow: 0 10px 28px rgba(0, 0, 0, 0.55); font-size: 13px; font-weight: 600; white-space: nowrap; }
  .hover.flip { translate: calc(-100% - 28px) 0; }
  .hover b { font-family: var(--mono); font-weight: 600; }
  .hs { font-family: var(--mono); font-size: 11px; font-weight: 400; color: var(--muted); }
  .hud { position: absolute; top: 12px; left: 12px; display: flex; flex-direction: column; align-items: flex-start; gap: 6px; pointer-events: none; max-width: 62%; }
  .when { padding: 5px 10px; border-radius: 999px; background: rgba(14, 18, 26, 0.78); backdrop-filter: blur(6px); border: 1px solid var(--line); font-family: var(--mono); font-size: 10.5px; letter-spacing: 0.1em; text-transform: uppercase; color: var(--soft); }
  .tag { display: flex; flex-wrap: wrap; align-items: center; gap: 2px 8px; background: rgba(14, 18, 26, 0.78); backdrop-filter: blur(6px); border: 1px solid var(--line); border-radius: 10px; padding: 6px 10px; font-size: 12px; font-weight: 700; animation: tagin 0.4s var(--ease) both; }
  @keyframes tagin { from { opacity: 0; transform: translateY(-4px); } }
  .tag span { font-family: var(--mono); font-weight: 400; font-size: 11px; color: var(--muted); }
  .out { position: absolute; top: 12px; right: 12px; padding: 6px 14px; border-radius: 999px; background: var(--text); color: #0a0d13; font-family: var(--mono); font-size: 12px; font-weight: 500; min-height: 32px; box-shadow: 0 6px 20px rgba(0, 0, 0, 0.5); animation: tagin 0.3s var(--ease) both; }
  .out:hover { background: #fff; transform: translateY(-1px); }
  .zoom { position: absolute; right: 12px; bottom: 12px; display: flex; flex-direction: column; z-index: 2; border-radius: 10px; overflow: hidden; border: 1px solid var(--outline); background: rgba(14, 18, 26, 0.85); backdrop-filter: blur(6px); }
  .zoom button { width: 34px; height: 32px; background: transparent; color: var(--text); font-size: 18px; line-height: 1; text-align: center; }
  .zoom button + button { border-top: 1px solid var(--line); }
  .zoom button:hover:not(:disabled) { background: rgba(255, 255, 255, 0.1); }
  .zoom button:disabled { opacity: 0.35; }
  @media (max-width: 700px) {
    .inner { min-width: 780px; }
    .dot { width: 16px; height: 16px; margin: -8px 0 0 -8px; }
    .dot::after { content: ''; position: absolute; inset: -10px; }
    .hud { max-width: 55%; }
    .map .out { top: auto; bottom: 12px; right: auto; left: 12px; }
    .hover { display: none; }
  }
</style>
