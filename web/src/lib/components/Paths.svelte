<script lang="ts">
  import type { CountryReaction } from '#lib/types.ts';
  import { pct1, shortDate } from '#lib/format.ts';
  import { TIPS } from '#lib/tips.ts';
  import { WIN_OFFSETS } from '#lib/frame.ts';
  import Tip from './Tip.svelte';

  // Every country's path on one chart: percent move since the last close before the event, day by day.
  // All lines start together at zero; the selected country is drawn bright, and pointing at the chart
  // picks out the nearest line.
  let { eventId, countries, selected, offset, last, onpick }: {
    eventId: string; countries: CountryReaction[]; selected: string; offset: number; last: number; onpick: (code: string) => void;
  } = $props();

  const W = 700, H = 240, L = 44, R = 62, T = 12, B = 26;
  // Day -1 is the pre-event close, where every line is at zero.
  const lines = $derived(countries.map((c) => ({
    c, pts: [{ offset: -1, cum: 0, date: '' }, ...c.trace.filter((p) => p.offset >= 0).map((p) => ({ offset: p.offset, cum: p.cum, date: p.date }))]
  })).filter((l) => l.pts.length > 1));
  const lo = $derived(Math.min(-1, ...lines.flatMap((l) => l.pts.map((p) => p.cum))));
  const hi = $derived(Math.max(1, ...lines.flatMap((l) => l.pts.map((p) => p.cum))));
  const x = (off: number) => L + ((off + 1) / Math.max(1, last + 1)) * (W - L - R);
  const y = (v: number) => T + ((hi - v) / (hi - lo)) * (H - T - B);
  const d = (pts: { offset: number; cum: number }[]) => 'M' + pts.map((p) => `${x(p.offset).toFixed(1)},${y(p.cum).toFixed(1)}`).join('L');
  const yTicks = $derived.by(() => {
    const range = hi - lo;
    const step = [1, 2, 5, 10, 20, 50].find((s) => range / s <= 6) ?? 100;
    const out: number[] = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(v);
    return out;
  });
  const xTicks = $derived(last <= 6 ? Array.from({ length: last + 1 }, (_, i) => i) : [0, 5, 10, 15, 20, 25, 30].filter((t) => t <= last));
  const endOf = (l: (typeof lines)[number]) => l.pts[l.pts.length - 1];
  const tone = (v: number) => (v >= 0 ? '#78ABFF' : '#FF6B7C');

  let svg: SVGSVGElement | undefined = $state();
  let hot = $state<{ code: string; offset: number } | null>(null);
  function move(e: PointerEvent) {
    const r = svg!.getBoundingClientRect();
    const mx = ((e.clientX - r.left) / r.width) * W, my = ((e.clientY - r.top) / r.height) * H;
    const off = Math.max(0, Math.min(last, Math.round(((mx - L) / (W - L - R)) * (last + 1) - 1)));
    let best: { code: string; dist: number } | null = null;
    for (const l of lines) {
      const p = l.pts.find((q) => q.offset === off);
      if (!p) continue;
      const dist = Math.abs(y(p.cum) - my);
      if (!best || dist < best.dist) best = { code: l.c.code, dist };
    }
    hot = best && best.dist < 60 ? { code: best.code, offset: off } : null;
  }
  const hotLine = $derived(lines.find((l) => l.c.code === hot?.code));
  const hotPt = $derived(hotLine?.pts.find((p) => p.offset === hot?.offset));
  const selLine = $derived(lines.find((l) => l.c.code === selected));
</script>

<div class="paths">
  <div class="head">
    <span class="label"><Tip text={TIPS.paths}>Every market's path</Tip></span>
    <span class="hint">% move since the last close before the event · point to trace one, click to select it</span>
  </div>
  {#if last < 1 || !lines.length}
    <div class="empty">The days after this event have not traded yet; the paths fill in as they do.</div>
  {:else}
    {#key eventId}
    <div class="plot">
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions: a pointer shortcut; every country is also a button on the map, tiles and strip -->
      <svg bind:this={svg} viewBox="0 0 {W} {H}" role="img" aria-label="Percent move of every country since the close before the event"
        onpointermove={move} onpointerleave={() => (hot = null)} onclick={() => hot && onpick(hot.code)}>
        {#each yTicks as t}
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} class="grid" class:zero={t === 0} />
          <text x={L - 8} y={y(t) + 3.5} class="ax" text-anchor="end">{t > 0 ? '+' : ''}{t}%</text>
        {/each}
        {#each xTicks as t}
          <text x={x(t)} y={H - 8} class="ax" text-anchor="middle">{t === 0 ? 'Event' : '+' + t}</text>
        {/each}
        {#each WIN_OFFSETS.filter((o) => o <= last && o > 0) as o}
          <line x1={x(o)} x2={x(o)} y1={T} y2={H - B} class="win" />
        {/each}
        <g class="reveal">
          {#each lines as l (l.c.code)}
            <path d={d(l.pts)} class="ln" class:fade={hot != null} stroke={tone(endOf(l).cum)} />
          {/each}
          {#if selLine}
            <path d={d(selLine.pts)} class="ln sel" />
            <text x={x(endOf(selLine).offset) + 7} y={y(endOf(selLine).cum) + 4} class="tag sel">{selLine.c.code} {pct1(endOf(selLine).cum)}</text>
          {/if}
          {#if hotLine && hotLine.c.code !== selected}
            <path d={d(hotLine.pts)} class="ln hot" stroke={tone(endOf(hotLine).cum)} />
            <text x={x(endOf(hotLine).offset) + 7} y={y(endOf(hotLine).cum) + 4} class="tag" fill={tone(endOf(hotLine).cum)}>{hotLine.c.code} {pct1(endOf(hotLine).cum)}</text>
          {/if}
        </g>
        <line x1="0" x2="0" y1={T} y2={H - B} class="now" style:transform="translateX({x(offset)}px)" />
        {#if hotPt && hot}
          <line x1={x(hot.offset)} x2={x(hot.offset)} y1={T} y2={H - B} class="cross" />
          <circle cx={x(hotPt.offset)} cy={y(hotPt.cum)} r="4" fill={tone(hotPt.cum)} stroke="#0A0D13" stroke-width="1.5" />
        {/if}
      </svg>
      {#if hotLine && hotPt && hot}
        <div class="pop" class:flip={x(hot.offset) > W * 0.6} style:left="{(x(hot.offset) / W) * 100}%" style:top="{(y(hotPt.cum) / H) * 100}%" aria-hidden="true">
          <b>{hotLine.c.name}</b>
          <span style:color={tone(hotPt.cum)}>{pct1(hotPt.cum)}</span>
          <small>{hot.offset === 0 ? 'Event day' : `Day +${hot.offset}`}{hotPt.date ? ' · ' + shortDate(hotPt.date) : ''}</small>
        </div>
      {/if}
    </div>
    {/key}
  {/if}
</div>

<style>
  .paths { background: var(--page); border: 1px solid var(--line); border-radius: var(--r); padding: 14px 16px 8px; }
  .head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 12px; margin-bottom: 6px; }
  .hint { font-size: 12px; color: var(--muted); }
  .plot { position: relative; }
  svg { display: block; width: 100%; height: auto; cursor: crosshair; touch-action: pan-y; }
  .grid { stroke: rgba(255, 255, 255, 0.06); stroke-width: 1; vector-effect: non-scaling-stroke; }
  .grid.zero { stroke: rgba(255, 255, 255, 0.3); }
  .ax { font-family: var(--mono); font-size: 10px; fill: var(--muted); }
  .win { stroke: rgba(255, 255, 255, 0.1); stroke-dasharray: 3 4; vector-effect: non-scaling-stroke; }
  .ln { fill: none; stroke-width: 1.2; stroke-opacity: 0.42; stroke-linejoin: round; stroke-linecap: round; vector-effect: non-scaling-stroke; transition: stroke-opacity 0.2s ease; pointer-events: none; }
  .ln.fade { stroke-opacity: 0.16; }
  .ln.sel { stroke: #fff; stroke-width: 2.2; stroke-opacity: 1; filter: drop-shadow(0 0 5px rgba(255, 255, 255, 0.55)); }
  .ln.hot { stroke-width: 2.2; stroke-opacity: 1; }
  .tag { font-family: var(--mono); font-size: 10.5px; font-weight: 600; pointer-events: none; }
  .tag.sel { fill: #fff; }
  .now { stroke: rgba(255, 255, 255, 0.55); stroke-width: 1; vector-effect: non-scaling-stroke; transition: transform 0.4s linear; pointer-events: none; }
  .cross { stroke: rgba(255, 255, 255, 0.25); vector-effect: non-scaling-stroke; pointer-events: none; }
  /* The lines fan out from the event, left to right. */
  .reveal { clip-path: inset(0 100% 0 0); animation: fan 1.5s cubic-bezier(0.3, 0.6, 0.2, 1) 0.15s forwards; }
  @keyframes fan { to { clip-path: inset(0 0 0 0); } }
  .pop { position: absolute; z-index: 2; pointer-events: none; translate: 12px -50%; display: flex; flex-direction: column; gap: 1px; padding: 7px 10px; border-radius: 10px; background: rgba(14, 18, 26, 0.94); backdrop-filter: blur(8px); border: 1px solid var(--outline); box-shadow: 0 10px 28px rgba(0, 0, 0, 0.55); font-size: 12px; white-space: nowrap; }
  .pop.flip { translate: calc(-100% - 12px) -50%; }
  .pop span { font-family: var(--mono); font-weight: 600; font-size: 14px; }
  .pop small { font-family: var(--mono); font-size: 10px; color: var(--muted); }
  @media (max-width: 700px) { .paths { padding: 12px 8px 6px 12px; } .ax, .tag { font-size: 13px; } }
</style>
