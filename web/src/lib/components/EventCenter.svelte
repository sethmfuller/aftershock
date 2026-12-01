<script lang="ts">
  import { untrack } from 'svelte';
  import type { EventDetail, EventSummary, View } from '#lib/types.ts';
  import { envelopePoints, longDate, magColor, metricText, toneFor, LEGEND, Z_STEPS, RAW_STEPS, type Mode } from '#lib/format.ts';
  import { TIPS } from '#lib/tips.ts';
  import Tip from './Tip.svelte';
  import WorldMap from './WorldMap.svelte';
  import { whenMostlyVisible } from '#lib/visible.ts';
  import TileGrid from './TileGrid.svelte';
  import CompareView from './CompareView.svelte';
  import PortfolioLens from './PortfolioLens.svelte';
  import type { Holding } from '#lib/portfolio.ts';

  let { event, events, win, mode, view, selected, zoomed, mix, useMix, onmix, onwin, onmode, onview, onpick, onzoomout, onsubject, onevent }: {
    event: EventDetail; events: EventSummary[]; win: number; mode: Mode; view: View; useMix: boolean; onsubject: (v: string) => void; onevent: (id: string) => void; selected: string; zoomed: boolean; mix: Holding[]; onmix: (m: Holding[]) => void;
    onwin: (i: number) => void; onmode: (m: Mode) => void; onview: (v: View) => void;
    onpick: (code: string, zoom: boolean) => void; onzoomout: () => void;
  } = $props();

  // A new event starts at the top of the pane, not wherever the last one was scrolled to.
  let pane: HTMLElement | undefined = $state();
  // (Not in the compare view, where picking a row would otherwise throw you back up from the list.)
  $effect(() => { event.id; if (untrack(() => view) !== 'compare') pane?.scrollTo({ top: 0 }); });
  const steps = $derived((mode === 'z' ? Z_STEPS : RAW_STEPS).map((v) => (mode === 'z' ? v + 'x' : v + '%')).join(', '));
  const cs = $derived(event.countries);
  const n = $derived(cs.length);
  // Counts use only countries that have a value for the window; a recent event may not have
  // enough trading days yet for the later windows, and missing must not read as "did not fall".
  const withValue = (i: number) => cs.filter((c) => c.moves[i] != null);
  const ready = $derived(event.windows.map((_, i) => withValue(i).length > 0));
  const nWin = $derived(withValue(win).length);
  const fell = $derived(withValue(win).filter((c) => c.moves[win]! < 0).length);
  const nMonth = $derived(withValue(3).length);
  const upAfterMonth = $derived(withValue(3).filter((c) => c.moves[3]! >= 0).length);
  const top = $derived.by(() => {
    const key = (c: (typeof cs)[number]) => Math.abs((mode === 'z' ? c.z[win] : c.moves[win]) ?? 0);
    return [...cs].sort((a, b) => key(b) - key(a))[0];
  });
  // Windows end on trading-day offsets 0, 1, 5 and 21 from the event day.
  const WIN_OFFSETS = [0, 1, 5, 21];
  const tr = $derived(event.world_trace);
  // The world trace draws itself left to right, like a seismograph pen, once it is mostly on screen;
  // the window marks appear as the pen passes them and the event-day mark pulses. Replays per event.
  const DRAW_SECONDS = 1.4;
  let traceEl: HTMLElement | undefined = $state();
  let traceSeen = $state('');
  const drawing = $derived(traceSeen === event.id);
  $effect(() => {
    const id = event.id;
    if (!traceEl) return;
    return whenMostlyVisible(traceEl, () => (traceSeen = id));
  });
  const markX = (off: number) => {
    const i = tr.findIndex((p) => p.offset === off);
    return i < 0 ? null : (i / (tr.length - 1)) * 100;
  };
</script>

<section class="panel" bind:this={pane}>
  <div>
    <div class="head">
      <span class="label">{longDate(event.date)}</span>
      <Tip text={TIPS.magnitude}><span class="badge" style:background={magColor(event.level)}>
        MAGNITUDE {event.magnitude == null ? 'n/a' : event.magnitude.toFixed(1)}{#if event.level}{' · ' + event.level.toUpperCase()}{/if}
      </span></Tip>
    </div>
    <h2>{event.title}</h2>
    {#if event.note}<p class="note">{event.note}</p>{/if}
  </div>

  <div class="kpis m4">
    <div class="kpi">
      <div class="label"><Tip text={TIPS.fell}>Fell at this point</Tip></div>
      {#if nWin}
        <div class="big" style:color="var(--fell)">{fell} <small>of {nWin}</small></div>
      {:else}
        <div class="big na">n/a <small>not enough trading days yet</small></div>
      {/if}
    </div>
    <div class="kpi">
      <div class="label"><Tip text={TIPS.mostUnusual}>{mode === 'z' ? 'Most unusual move' : 'Biggest move'}</Tip></div>
      {#if top}
        <div class="big nowrap">
          {top.code}
          <span class="mono" style:color={toneFor(top.moves[win])}>{metricText(top.z[win], mode, top.moves[win])}</span>
        </div>
      {/if}
    </div>
    <div class="kpi">
      <div class="label"><Tip text={TIPS.upAfterMonth}>Up after one month</Tip></div>
      {#if nMonth}
        <div class="big" style:color="var(--rose)">{upAfterMonth} <small>of {nMonth}</small></div>
      {:else}
        <div class="big na">n/a <small>not enough trading days yet</small></div>
      {/if}
    </div>
  </div>

  <div class="trace m5" bind:this={traceEl}>
    <div class="tracehead label"><span><Tip text={TIPS.worldAftershock}>World aftershock</Tip></span><span><Tip text={TIPS.normalSwing}>Average size of move across {n} countries (x normal swing)</Tip></span></div>
    {#key event.id}
    <div class="plot" class:draw={drawing} style:--draw="{DRAW_SECONDS}s">
      <svg viewBox="0 0 600 72" preserveAspectRatio="none" role="img" aria-label="Average size of market moves around the event">
        <line x1="0" y1="36" x2="600" y2="36" stroke="#3A3D44" vector-effect="non-scaling-stroke" />
        <polygon points={envelopePoints(tr, 600, 72, 4)} fill="#3B82F6" fill-opacity="0.35" stroke="#3B82F6" stroke-width="1.5" vector-effect="non-scaling-stroke" />
      </svg>
      <span class="pen" aria-hidden="true"></span>
      {#each WIN_OFFSETS as off, i}
        {@const x = markX(off)}
        {#if x != null}
          <div class="mark" class:on={i === win} style:left="{x}%" style:--x={x}></div>
          {#if off === 0}<span class="evdot" style:left="{x}%" style:--x={x} aria-hidden="true"></span>{/if}
          <span class="marklabel" class:on={i === win} style:--x={x} style:left="{x}%" style:top="{i % 2 ? 88 : 74}px" style:transform="translateX({i === 3 ? '-100%' : '0'})">{event.windows[i]}</span>
        {/if}
      {/each}
    </div>
    {/key}
  </div>

  <div class="controls m1">
    <span class="label"><Tip text={TIPS.windows}>Show reaction at</Tip></span>
    {#each event.windows as w, i}
      <button class="seg blue" aria-pressed={i === win} disabled={!ready[i]} title={ready[i] ? undefined : 'Not enough trading days since the event yet'} onclick={() => onwin(i)}>{w}</button>
    {/each}
    <span class="right">
      <button class="seg" aria-pressed={view === 'map'} onclick={() => onview('map')}>World map</button>
      <button class="seg" aria-pressed={view === 'tiles'} onclick={() => onview('tiles')}>Tiles</button>
      <button class="seg" aria-pressed={view === 'compare'} onclick={() => onview('compare')}>Compare</button>
      <span class="label gap">Measure</span>
      <Tip text={TIPS.vsNormal} focusable={false}><button class="seg" aria-pressed={mode === 'z'} onclick={() => onmode('z')}>Vs normal</button></Tip>
      <Tip text={TIPS.rawMove} focusable={false}><button class="seg" aria-pressed={mode === 'raw'} onclick={() => onmode('raw')}>% move</button></Tip>
    </span>
  </div>

  <div class="viz m2">
  {#if view === 'map'}
    <WorldMap eventId={event.id} countries={cs} {win} {mode} {selected} {zoomed} {onpick} {onzoomout} />
  {:else if view === 'compare'}
    <CompareView {events} current={event.id} {selected} {win} windowLabel={event.windows[win]} {mode} {mix} {useMix} {onsubject} {onevent} />
  {:else}
    <TileGrid countries={cs} {win} {mode} {selected} onpick={(c) => onpick(c, false)} />
  {/if}
  </div>

  {#if view !== 'compare'}
  <div class="legend mono m3">
    <span>Fell</span>
    {#each LEGEND as c}<i style:background={c}></i>{/each}
    <span>Rose</span>
    <span class="legnote">{mode === 'z' ? 'Colour shows how unusual the move is for each country.' : 'Colour shows the raw percent move.'} Shades step up at {steps}, in either direction; gray is smaller.</span>
  </div>
  {/if}
  <div class="m6"><PortfolioLens {event} {win} {mix} {onmix} /></div>
  <div class="method">{event.method_note}</div>
</section>

<style>
  .panel { flex: 999 1 480px; min-width: 0; background: var(--panel); border: 1px solid var(--line); border-radius: 6px; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18); padding: 20px; display: flex; flex-direction: column; gap: 16px; }
  @media (min-width: 1000px) {
    .panel { overflow-y: auto; min-height: 0; }
    .panel > :global(*) { flex-shrink: 0; }
  }
  .head { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
  .badge { padding: 3px 9px; border-radius: 999px; box-shadow: 0 1px 4px rgba(0, 0, 0, 0.35); font-family: var(--mono); font-size: 11px; letter-spacing: 0.06em; color: #fff; }
  h2 { text-wrap: balance; margin: 12px 0 0; font-family: var(--serif); font-weight: 600; font-size: 36px; line-height: 1.08; letter-spacing: -0.01em; }
  .note { margin: 12px 0 0; font-size: 15px; line-height: 1.55; color: #d5d8de; max-width: 640px; text-wrap: pretty; }
  .kpis { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
  .kpi { box-shadow: inset 0 2px 0 rgba(59, 130, 246, 0.35); background: var(--page); border: 1px solid var(--line); border-radius: 6px; padding: 12px; transition: border-color 0.18s ease, transform 0.18s ease; }
  .kpi:hover { border-color: var(--outline); transform: translateY(-1px); }
  .kpi .label { font-size: 10px; letter-spacing: 0.05em; white-space: nowrap; }
  .big { margin-top: 8px; font-weight: 700; font-size: 28px; letter-spacing: -0.02em; }
  .big small { font-size: 13px; font-weight: 500; color: var(--muted); letter-spacing: 0; }
  .nowrap { white-space: nowrap; font-size: 24px; }
  .big.na { color: var(--muted); }
  .mono { font-family: var(--mono); font-size: 13px; font-weight: 500; }
  .trace { background: var(--page); border: 1px solid var(--line); border-radius: 6px; padding: 12px 16px 10px; }
  .tracehead { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 2px 16px; margin-bottom: 10px; text-transform: none; }
  .tracehead span:last-child { text-align: right; }
  .tracehead span:first-child { text-transform: uppercase; white-space: nowrap; }
  .plot { position: relative; height: 102px; }
  .plot svg { filter: drop-shadow(0 0 5px rgba(59, 130, 246, 0.35)); position: absolute; left: 0; top: 0; width: 100%; height: 72px; }
  .mark { position: absolute; top: 0; height: 72px; width: 0; border-left: 1px dashed var(--outline); }
  .mark.on { border-color: var(--accent); }
  .marklabel { position: absolute; top: 74px; white-space: nowrap; font-family: var(--mono); font-size: 10px; color: var(--muted); }
  .marklabel.on { color: var(--accent); }
  /* Self-drawing trace (see the script). Everything waits, paused, until .draw is set. */
  .plot svg { clip-path: inset(0 100% 0 0); animation: draw var(--draw) linear both paused; }
  @keyframes draw { to { clip-path: inset(0 0 0 0); } }
  .pen { position: absolute; top: 0; left: 0; width: 2px; height: 72px; margin-left: -1px; background: var(--accent); border-radius: 1px; opacity: 0; pointer-events: none; animation: pen var(--draw) linear both paused; }
  @keyframes pen { 0% { left: 0; opacity: 1; } 90% { opacity: 1; } 100% { left: 100%; opacity: 0; } }
  .mark, .marklabel { animation: markin 0.3s ease-out both paused; animation-delay: calc(var(--x) * var(--draw) / 100); }
  @keyframes markin { from { opacity: 0; } to { opacity: 1; } }
  .evdot { position: absolute; top: 36px; width: 8px; height: 8px; margin: -4px 0 0 -4px; border-radius: 50%; background: var(--accent); opacity: 0; pointer-events: none; animation: evpulse 0.9s ease-out both paused; animation-delay: calc(var(--x) * var(--draw) / 100); }
  @keyframes evpulse { 0% { opacity: 1; transform: scale(0.6); box-shadow: 0 0 0 0 rgba(59, 130, 246, 0.6); } 100% { opacity: 0; transform: scale(1); box-shadow: 0 0 0 14px rgba(59, 130, 246, 0); } }
  .draw svg, .draw .pen, .draw .mark, .draw .marklabel, .draw .evdot { animation-play-state: running; }
  @media (prefers-reduced-motion: reduce) {
    .plot svg, .mark, .marklabel { animation: none; clip-path: none; }
    .pen, .evdot { display: none; }
  }
  .controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 8px; }
  .controls .label { margin-right: 4px; }
  .right { flex: 1 0 100%; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .gap { margin-left: auto; margin-right: 4px; }
  .viz { margin-top: -4px; }
  .legend { display: flex; align-items: center; flex-wrap: wrap; gap: 6px; margin-top: -4px; font-size: 11px; color: var(--muted); }
  .legend i { width: 14px; height: 12px; border-radius: 3px; box-shadow: inset 0 0 0 1px rgba(255, 255, 255, 0.08); display: inline-block; }
  .legnote { margin-left: 8px; line-height: 1.5; font-family: Inter, sans-serif; }
  @media (max-width: 700px) {
    /* Phones: the map and its controls come straight after the headline. */
    .m1 { order: 1; } .m2 { order: 2; } .m3 { order: 3; } .m4 { order: 4; } .m5 { order: 5; } .m6 { order: 6; } .method { order: 7; }
    .panel { padding: 12px; gap: 12px; }
    .controls { margin-top: 0; }
    .viz, .legend { margin-top: 0; }
    h2 { font-size: 28px; margin-top: 8px; }
    .note { font-size: 14px; }
    .kpis { gap: 6px; }
    .kpi { padding: 10px; }
    .big { font-size: 22px; }
    .nowrap { font-size: 18px; }
    .big small { display: block; font-size: 11px; line-height: 1.3; }
    .kpi .label { font-size: 10px; letter-spacing: 0.04em; }
    .tracehead { flex-direction: column; gap: 2px; }
    .controls { display: grid; grid-template-columns: repeat(4, 1fr); }
    .controls > .label { grid-column: 1 / -1; margin: 4px 0 0; }
    .controls .seg { text-align: center; padding-left: 4px; padding-right: 4px; }
    @media (max-width: 400px) { .controls .seg { font-size: 11px; } }
    .controls .right { grid-column: 1 / -1; margin: 6px 0 0; display: grid; grid-template-columns: 1fr 1fr; }
    .controls .right .gap { grid-column: 1 / -1; margin: 4px 0 0; }
    .controls .right :global(.tip) { display: block; }
    .controls .right :global(.tip .seg) { width: 100%; }
    .legend { flex-wrap: wrap; }
    .legnote { margin: 4px 0 0; flex-basis: 100%; }
  }
  .method { font-size: 12px; line-height: 1.5; color: var(--muted); padding-top: 4px; }
</style>
