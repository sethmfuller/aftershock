<script lang="ts">
  import geo from '#lib/geo.json';
  import type { CountryReaction } from '#lib/types.ts';
  import { fillFor, metricText, toneFor, type Mode } from '#lib/format.ts';
  import { SMALL_COUNTRIES } from '#lib/layout.ts';

  let { eventId, countries, win, mode, selected, zoomed, onpick, onzoomout }: {
    eventId: string; countries: CountryReaction[]; win: number; mode: Mode; selected: string; zoomed: boolean;
    onpick: (code: string, zoom: boolean) => void; onzoomout: () => void;
  } = $props();

  type GeoCountry = { d: string; bb: number[]; cen: number[]; name: string };
  const G = geo.c as Record<string, GeoCountry>;
  const value = (c: CountryReaction) => (mode === 'z' ? c.z[win] : c.moves[win]);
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
  const hovered = $derived(byCode.get(hover));
  const selName = $derived(byCode.get(selected)?.name ?? '');
</script>

<div class="map">
  <div class="scroll" bind:this={scroller}>
  <!-- svelte-ignore a11y_no_static_element_interactions: gestures are an extra; the +/- buttons and country buttons are the accessible controls -->
  <div
    class="inner" class:pan={cur.k > 1.001} bind:this={innerEl}
    onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={up} onclickcapture={swallowClick}
  >
  <svg bind:this={svgEl} viewBox="0 0 {geo.W} {geo.H}" role="img" aria-label="World map coloured by market reaction">
    <g class="scene" class:live={gesturing} style:transform="translate({cur.tx}px, {cur.ty}px) scale({cur.k})">
      <path d={geo.rest} fill="#2E3136" stroke="#1E2024" stroke-width="0.9" vector-effect="non-scaling-stroke" />
      {#key eventId}
      {#each order as code (code)}
        {@const c = byCode.get(code)!}
        <path
          class="land"
          d={G[code].d}
          fill={fillFor(value(c), mode)}
          stroke={code === selected ? '#F2F3F5' : '#1E2024'}
          stroke-width={code === selected ? 2 : 0.9}
          vector-effect="non-scaling-stroke"
          stroke-linejoin="round"
          role="button"
          tabindex="0"
          aria-label="{c.name}, {metricText(c.z[win], mode, c.moves[win])}"
          onpointerenter={() => (hover = code)}
          onpointerleave={() => (hover = '')}
          onfocus={() => (hover = code)}
          onblur={() => (hover = '')}
          onclick={() => onpick(code, true)}
          onkeydown={(e) => (e.key === 'Enter' || e.key === ' ') && onpick(code, true)}
        />
      {/each}
      {/key}
    </g>
  </svg>
  {#if cur.k <= 1.001}
    {#each SMALL_COUNTRIES as code}
      {#if G[code] && byCode.get(code)}
        <button
          class="dot" class:on={code === selected}
          style:left="{(G[code].cen[0] / geo.W) * 100}%" style:top="{(G[code].cen[1] / geo.H) * 100}%"
          aria-label={byCode.get(code)!.name} onclick={() => onpick(code, true)}
        ></button>
      {/if}
    {/each}
  {/if}
  </div>
  </div>
  {#if hovered}
    <div class="hover" aria-hidden="true">{hovered.name} <b style:color={toneFor(hovered.moves[win])}>{metricText(hovered.z[win], mode, hovered.moves[win])}</b></div>
  {/if}
  {#if zoomed}
    <div class="tag">{selName} <span>company markers need a data source (not built yet)</span></div>
  {/if}
  {#if zoomed || pz}
    <button class="out" onclick={() => { pz = null; if (zoomed) onzoomout(); }}>World view</button>
  {/if}
  <div class="zoom">
    <button aria-label="Zoom in" onclick={() => step(1.6)} disabled={cur.k >= MAX_K}>+</button>
    <button aria-label="Zoom out" onclick={() => step(1 / 1.6)} disabled={cur.k <= 1.001}>−</button>
  </div>
</div>

<style>
  .map { position: relative; background: var(--page); border: 1px solid var(--line); border-radius: 6px; overflow: hidden; }
  .scroll { overflow-x: auto; overscroll-behavior-x: contain; }
  .inner { position: relative; aspect-ratio: 1000 / 520; }
  @media (max-width: 700px) { .inner { min-width: 780px; } .dot { width: 16px; height: 16px; margin: -8px 0 0 -8px; } .dot::after { content: ''; position: absolute; inset: -10px; } .tag { flex-wrap: wrap; max-width: 55%; gap: 2px 8px; } .map .out { top: auto; bottom: 10px; } }
  svg { position: absolute; inset: 0; width: 100%; height: 100%; }
  .inner.pan { touch-action: none; cursor: grab; }
  .inner:not(.pan) { touch-action: pan-y; }
  .scene { transform-origin: 0 0; transition: transform 0.8s cubic-bezier(0.2, 0.7, 0.2, 1); }
  .scene.live { transition: none; }
  @media (prefers-reduced-motion: reduce) { .scene { transition: none; } }
  path[role='button'] { cursor: pointer; outline: none; }
  path[role='button']:focus-visible { stroke: #fff; stroke-width: 2; }
  .dot { position: absolute; width: 12px; height: 12px; margin: -6px 0 0 -6px; padding: 0; border-radius: 50%; background: transparent; border: 1.5px solid #f2f3f5; }
  .dot.on { background: #f2f3f5; animation: ping 1.8s ease-out infinite; }
  @keyframes ping { 0% { box-shadow: 0 0 0 0 rgba(242, 243, 245, 0.55); } 100% { box-shadow: 0 0 0 12px rgba(242, 243, 245, 0); } }
  @media (prefers-reduced-motion: reduce) { .dot.on { animation: none; } }
  path[role='button'] { transition: filter 0.15s ease; }
  path[role='button']:hover { filter: brightness(1.25); }
  .hover { position: absolute; left: 10px; bottom: 10px; z-index: 2; pointer-events: none; padding: 6px 10px; border-radius: 4px; background: rgba(20, 22, 26, 0.92); backdrop-filter: blur(4px); border: 1px solid var(--outline); box-shadow: 0 2px 8px rgba(0, 0, 0, 0.4); font-size: 12px; font-weight: 600; }
  .hover b { font-family: var(--mono); font-weight: 500; margin-left: 6px; }
  .tag { position: absolute; top: 10px; left: 10px; display: flex; align-items: center; gap: 8px; background: var(--page); border-radius: 4px; padding: 6px 10px; font-size: 12px; font-weight: 700; }
  .tag span { font-family: var(--mono); font-weight: 500; font-size: 11px; color: var(--muted); }
  .out { position: absolute; top: 10px; right: 10px; padding: 6px 12px; border-radius: 4px; background: var(--text); color: var(--page); font-family: var(--mono); font-size: 12px; min-height: 32px; box-shadow: 0 2px 8px rgba(0, 0, 0, 0.4); }
  .zoom { position: absolute; right: 10px; bottom: 10px; display: flex; flex-direction: column; gap: 4px; z-index: 2; }
  .zoom button { width: 32px; height: 32px; border-radius: 4px; background: var(--page); border: 1px solid var(--outline); color: var(--text); font-size: 18px; line-height: 1; }
  .zoom button:disabled { opacity: 0.4; }
  .out:hover { background: #fff; transform: translateY(-1px); }
</style>
