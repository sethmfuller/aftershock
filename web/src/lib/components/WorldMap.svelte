<script lang="ts">
  import geo from '#lib/geo.json';
  import type { CountryReaction } from '#lib/types.ts';
  import { fillFor, metricText, toneFor, type Mode } from '#lib/format.ts';
  import { SMALL_COUNTRIES } from '#lib/layout.ts';
  import { playShockwave } from '#lib/shockwave.ts';

  let { eventId, magnitude = null, countries, win, mode, selected, zoomed, onpick, onzoomout }: {
    eventId: string; magnitude?: number | null; countries: CountryReaction[]; win: number; mode: Mode; selected: string; zoomed: boolean;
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
  // Ripple: when an event loads, rings spread across the map from the country with the largest
  // event-day move (vs normal, else raw) and each country fades in as the first ring reaches it.
  // This is a visual only; it does not claim where the event began.
  const RING_SECONDS = 1.8;
  const origin = $derived.by(() => {
    let best = '';
    let bestV = -1;
    for (const c of countries) {
      const v = Math.abs(c.z[0] ?? c.moves[0] ?? 0);
      if (G[c.code] && v > bestV) { best = c.code; bestV = v; }
    }
    return best;
  });
  const reveal = (code: string) => {
    if (!origin || code === origin) return 0;
    const [ox, oy] = G[origin].cen;
    const [x, y] = G[code].cen;
    return (Math.hypot(x - ox, y - oy) / geo.W) * RING_SECONDS;
  };
  // The ripple waits until the map is mostly on screen (half of it, or most of the viewport's height
  // when the map is taller than the screen); it restarts for each new event.
  let mapEl: HTMLElement | undefined = $state();
  let seen = $state('');
  const go = $derived(seen === eventId);
  $effect(() => {
    const id = eventId;
    if (!mapEl) return;
    if (typeof IntersectionObserver === 'undefined') { seen = id; return; }
    const io = new IntersectionObserver(
      (entries) => {
        const e = entries[entries.length - 1];
        const tall = e.rootBounds ? e.intersectionRect.height >= 0.6 * e.rootBounds.height : false;
        if (e.isIntersecting && (e.intersectionRatio >= 0.5 || tall)) { seen = id; io.disconnect(); }
      },
      { threshold: [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1] }
    );
    io.observe(mapEl);
    return () => io.disconnect();
  });
  // WebGL shockwave (shockwave.ts): once the ripple is armed, the map is drawn to a texture and a shader
  // bends it around the rings, harder for a bigger magnitude. If WebGL is missing it never turns on and
  // the CSS rings and fade-in above are what plays.
  let svgEl: SVGSVGElement | undefined = $state();
  let innerEl: HTMLElement | undefined = $state();
  let canvasEl: HTMLCanvasElement | undefined = $state();
  let fx = $state(false);
  // started: the visible ripple has begun (shader or, only if that fails, the CSS one). The CSS fade-in and
  // rings stay paused until then, so two ripples never play together.
  let started = $state(false);
  let cssRipple = $state(false);
  async function snapshot(): Promise<HTMLCanvasElement | null> {
    if (!svgEl || !innerEl) return null;
    const w = Math.min(1600, Math.round(innerEl.clientWidth * Math.min(window.devicePixelRatio || 1, 2)));
    const h = Math.round((w * geo.H) / geo.W);
    const clone = svgEl.cloneNode(true) as SVGSVGElement;
    clone.querySelectorAll('.ring').forEach((n) => n.remove());
    clone.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
    clone.setAttribute('width', String(w));
    clone.setAttribute('height', String(h));
    const img = new Image();
    img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(new XMLSerializer().serializeToString(clone));
    await img.decode();
    const c = document.createElement('canvas');
    c.width = w;
    c.height = h;
    c.getContext('2d')!.drawImage(img, 0, 0, w, h);
    return c;
  }
  $effect(() => {
    if (!go || !canvasEl || !origin || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const canvas = canvasEl;
    const [ox, oy] = G[origin].cen;
    let dead = false;
    let cancel: (() => void) | null = null;
    (async () => {
      try {
        const src = await snapshot();
        if (dead || !src) return;
        canvas.width = src.width;
        canvas.height = src.height;
        cancel = playShockwave({
          canvas, source: src,
          origin: [(view.k * ox + view.tx) / geo.W, (view.k * oy + view.ty) / geo.H],
          heightOverWidth: geo.H / geo.W,
          amp: 0.003 + 0.009 * Math.min(1, Math.max(0, (magnitude ?? 5) / 9)),
          background: [0x1e / 255, 0x20 / 255, 0x24 / 255],
          onDone: () => (fx = false)
        });
        fx = cancel !== null;
        if (!cancel) cssRipple = true;
      } catch { cssRipple = true; /* the CSS ripple is the fallback */ }
      started = true;
    })();
    return () => { dead = true; cancel?.(); fx = false; started = false; cssRipple = false; };
  });
  // Name and value of the country under the pointer or keyboard focus.
  let hover = $state('');
  const hovered = $derived(byCode.get(hover));
  const selName = $derived(byCode.get(selected)?.name ?? '');
</script>

<div class="map" class:fx bind:this={mapEl}>
  <div class="scroll" bind:this={scroller}>
  <div class="inner" bind:this={innerEl}>
  <svg bind:this={svgEl} class:go={started} class:css={cssRipple} viewBox="0 0 {geo.W} {geo.H}" role="img" aria-label="World map coloured by market reaction">
    <g class="scene" style:transform="translate({view.tx}px, {view.ty}px) scale({view.k})">
      <path d={geo.rest} fill="#2E3136" stroke="#1E2024" stroke-width="0.9" vector-effect="non-scaling-stroke" />
      {#key eventId}
      {#each order as code (code)}
        {@const c = byCode.get(code)!}
        <path
          class="land" style:animation-delay="{reveal(code).toFixed(2)}s"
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
      {#if origin}
        {#each [0, 1, 2] as i}
          <circle class="ring" cx={G[origin].cen[0]} cy={G[origin].cen[1]} r="10" fill="none" stroke="#F2F3F5" stroke-width="1.5" vector-effect="non-scaling-stroke" style:animation-delay="{(i * 0.45).toFixed(2)}s" aria-hidden="true" />
        {/each}
      {/if}
      {/key}
    </g>
  </svg>
  <canvas class="shock" bind:this={canvasEl} aria-hidden="true"></canvas>
  {#if !zoomed}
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
    <button class="out" onclick={onzoomout}>World view</button>
  {/if}
</div>

<style>
  .map { position: relative; background: var(--page); border: 1px solid var(--line); border-radius: 6px; overflow: hidden; }
  .scroll { overflow-x: auto; overscroll-behavior-x: contain; }
  .inner { position: relative; aspect-ratio: 1000 / 520; }
  @media (max-width: 700px) { .inner { min-width: 780px; } .dot { width: 16px; height: 16px; margin: -8px 0 0 -8px; } .dot::after { content: ''; position: absolute; inset: -10px; } .tag { flex-wrap: wrap; max-width: 55%; gap: 2px 8px; } .map .out { top: auto; bottom: 10px; } }
  svg { position: absolute; inset: 0; width: 100%; height: 100%; }
  /* Ripple (see the script): countries start dim and fade up in turn; three rings expand and fade. */
  .land { animation: reveal 0.5s ease-out both paused; }
  @keyframes reveal { from { opacity: 0.15; } to { opacity: 1; } }
  .ring { pointer-events: none; transform-box: fill-box; transform-origin: center; opacity: 0; display: none; animation: ring 1.8s linear both paused; }
  .go .land, .go .ring { animation-play-state: running; }
  .go.css .ring { display: block; }
  .shock { display: none; position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
  .fx .shock { display: block; }
  .fx .ring { display: none; }
  @keyframes ring { 0% { transform: scale(0.2); opacity: 0.9; } 100% { transform: scale(110); opacity: 0; } }
  @media (prefers-reduced-motion: reduce) { .land, .ring { animation: none; } .ring, .go.css .ring { display: none; } }
  .scene { transform-origin: 0 0; transition: transform 0.8s cubic-bezier(0.2, 0.7, 0.2, 1); }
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
  .out:hover { background: #fff; transform: translateY(-1px); }
</style>
