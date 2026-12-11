<script lang="ts">
  import type { WorldPoint } from '#lib/types.ts';
  import { envelopePoints, shortDate } from '#lib/format.ts';
  import { TIPS } from '#lib/tips.ts';
  import { WIN_OFFSETS } from '#lib/frame.ts';
  import { whenMostlyVisible } from '#lib/visible.ts';
  import Tip from './Tip.svelte';

  // The world trace doubles as a time control: drag along it (or press play) to step the map through
  // every trading day after the event. Days before the event have no move to show, so they cannot be picked.
  let { eventId, trace, windows, offset, replaying, playing, last, n, dateOf, onday, onplay, onexit }: {
    eventId: string; trace: WorldPoint[]; windows: string[]; offset: number; replaying: boolean; playing: boolean; last: number; n: number;
    dateOf: (offset: number) => string | null; onday: (offset: number) => void; onplay: () => void; onexit: () => void;
  } = $props();

  const first = $derived(trace[0]?.offset ?? 0);
  const span = $derived(Math.max(1, (trace[trace.length - 1]?.offset ?? 0) - first));
  const xOf = (off: number) => ((off - first) / span) * 100;
  const zAt = (off: number) => trace.find((p) => p.offset === off)?.z ?? null;

  // Draws itself left to right, like a seismograph pen, once it is mostly on screen. Replays per event.
  const DRAW_SECONDS = 1.4;
  let host: HTMLElement | undefined = $state();
  let seen = $state('');
  const drawing = $derived(seen === eventId);
  $effect(() => {
    const id = eventId;
    if (!host) return;
    return whenMostlyVisible(host, () => (seen = id));
  });

  let track: HTMLElement | undefined = $state();
  let hover = $state<number | null>(null);
  let dragging = false;
  const at = (e: PointerEvent) => {
    const r = track!.getBoundingClientRect();
    return Math.round(first + Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * span);
  };
  const pick = (off: number) => onday(Math.max(0, Math.min(last, off)));
  function down(e: PointerEvent) {
    dragging = true;
    track!.setPointerCapture(e.pointerId);
    pick(at(e));
  }
  function move(e: PointerEvent) {
    hover = at(e);
    if (dragging) pick(hover);
  }
  function up() { dragging = false; }
  function key(e: KeyboardEvent) {
    const step = e.key === 'ArrowRight' || e.key === 'ArrowUp' ? 1 : e.key === 'ArrowLeft' || e.key === 'ArrowDown' ? -1 : 0;
    if (e.key === 'Home') { e.preventDefault(); pick(0); }
    else if (e.key === 'End') { e.preventDefault(); pick(last); }
    else if (step) { e.preventDefault(); pick(offset + step); }
  }
  // Short names for the four set points marked on the trace (the buttons above carry the full names).
  const SHORT = ['Event', '+1d', '+1w', '+1m'];
  const dayText = (off: number) => (off === 0 ? 'Event day' : off > 0 ? `Day +${off}` : `${-off} ${off === -1 ? 'day' : 'days'} before`);
  const shown = $derived(hover ?? offset);
  const shownDate = $derived(dateOf(shown));
  const shownZ = $derived(zAt(shown));
</script>

<div class="scrub" bind:this={host}>
  <div class="top">
    <span class="label"><Tip text={TIPS.worldAftershock}>World aftershock</Tip></span>
    <span class="read" aria-live="off">
      <b>{dayText(shown)}</b>{#if shownDate}{' · ' + shortDate(shownDate)}{/if}{#if shownZ != null}<span class="sep">{' · '}</span><span class="z"><Tip text={TIPS.normalSwing}>{n} markets averaged {shownZ.toFixed(1)}x a normal swing</Tip></span>{/if}
    </span>
  </div>
  <div class="bar">
    <button class="play" class:playing aria-label={playing ? 'Pause replay' : 'Play replay'} title={TIPS.replay} onclick={onplay} disabled={last < 1}>
      {#if playing}
        <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><rect x="3" y="2" width="3.5" height="12" rx="1" fill="currentColor" /><rect x="9.5" y="2" width="3.5" height="12" rx="1" fill="currentColor" /></svg>
      {:else}
        <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><path d="M4 2.5v11a.6.6 0 0 0 .9.5l9-5.5a.6.6 0 0 0 0-1l-9-5.5a.6.6 0 0 0-.9.5z" fill="currentColor" /></svg>
      {/if}
    </button>
    {#key eventId}
    <div
      class="track" class:draw={drawing} style:--draw="{DRAW_SECONDS}s" bind:this={track}
      role="slider" tabindex="0" aria-label="Day shown on the map" aria-valuemin={0} aria-valuemax={last} aria-valuenow={offset} aria-valuetext={dayText(offset)}
      onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={up} onpointerleave={() => (hover = null)} onkeydown={key}
    >
      <i class="before" style:width="{xOf(0)}%"></i>
      <svg class="ink dim" viewBox="0 0 600 64" preserveAspectRatio="none" aria-hidden="true">
        <line x1="0" y1="32" x2="600" y2="32" stroke="rgba(255,255,255,0.10)" vector-effect="non-scaling-stroke" />
        <polygon points={envelopePoints(trace, 600, 64, 4)} fill="#4C8BFF" fill-opacity="0.16" stroke="#4C8BFF" stroke-opacity="0.55" stroke-width="1.2" vector-effect="non-scaling-stroke" />
      </svg>
      <!-- The part already played is brighter; it is the same drawing, clipped at the playhead. -->
      <svg class="ink lit" viewBox="0 0 600 64" preserveAspectRatio="none" aria-hidden="true" style:clip-path="inset(0 {100 - xOf(offset)}% 0 {xOf(0)}%)">
        <polygon points={envelopePoints(trace, 600, 64, 4)} fill="#6EA6FF" fill-opacity="0.5" stroke="#9CC2FF" stroke-width="1.5" vector-effect="non-scaling-stroke" />
      </svg>
      <span class="pen" aria-hidden="true"></span>
      {#each WIN_OFFSETS as off, i}
        {#if off <= span + first}
          <i class="mark" class:on={off === offset} style:left="{xOf(off)}%" style:--x={xOf(off)}></i>
          <span class="ml" class:on={off === offset} class:before0={i === 0} style:left="{xOf(off)}%" style:--x={xOf(off)} title={windows[i]}>{SHORT[i]}</span>
        {/if}
      {/each}
      {#if hover != null && hover !== offset}<i class="ghost" style:left="{xOf(hover)}%"></i>{/if}
      <i class="head" class:playing style:left="{xOf(offset)}%"><b></b></i>
    </div>
    {/key}
  </div>
  {#if replaying}
    <div class="note">
      <span>Showing <b>{dayText(offset).toLowerCase()}</b>: each market's move since its last close before the event.</span>
      <button class="seg exit" onclick={onexit}>Exit replay</button>
    </div>
  {/if}
</div>

<style>
  .scrub { background: var(--page); border: 1px solid var(--line); border-radius: var(--r); padding: 12px 16px 10px; }
  .top { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 2px 16px; margin-bottom: 10px; }
  .read { font-family: var(--mono); font-size: 11px; color: var(--muted); text-align: right; }
  .read b { color: var(--text); font-weight: 500; }
  .bar { display: flex; align-items: flex-start; gap: 12px; }
  .play { flex: none; width: 44px; height: 44px; margin-top: 10px; border-radius: 50%; display: grid; place-items: center; padding: 0; color: #fff; background: linear-gradient(180deg, #5f9bff, #3b78f2); box-shadow: 0 6px 22px rgba(59, 130, 246, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.35); }
  .play:not(.playing) svg { margin-left: 2px; }
  .play:hover:not(:disabled) { transform: scale(1.08); box-shadow: 0 8px 28px rgba(59, 130, 246, 0.7), inset 0 1px 0 rgba(255, 255, 255, 0.35); }
  .play:active:not(:disabled) { transform: scale(0.95); }
  .play.playing { background: var(--text); color: #0a0d13; box-shadow: 0 6px 22px rgba(255, 255, 255, 0.25); }
  .play:disabled { opacity: 0.35; cursor: not-allowed; }
  .track { position: relative; flex: 1; min-width: 0; height: 84px; cursor: ew-resize; touch-action: pan-y; outline: none; border-radius: 6px; }
  .track:focus-visible { box-shadow: 0 0 0 2px var(--accent); }
  .before { position: absolute; left: 0; top: 0; height: 64px; border-radius: 6px 0 0 6px; background: repeating-linear-gradient(135deg, rgba(255, 255, 255, 0.035) 0 4px, transparent 4px 8px); pointer-events: none; }
  .ink { position: absolute; left: 0; top: 0; width: 100%; height: 64px; pointer-events: none; }
  .lit { filter: drop-shadow(0 0 6px rgba(76, 139, 255, 0.6)); transition: clip-path 0.42s linear; }
  .mark { position: absolute; top: 0; height: 64px; width: 0; border-left: 1px dashed rgba(255, 255, 255, 0.2); pointer-events: none; }
  .mark.on { border-color: var(--accent); }
  .ml { position: absolute; top: 69px; padding: 0 3px; white-space: nowrap; font-family: var(--mono); font-size: 10px; color: var(--muted); pointer-events: none; }
  .ml.before0 { translate: -100% 0; }
  .ml.on { color: var(--rose); }
  .ghost { position: absolute; top: 0; height: 64px; width: 1px; background: rgba(255, 255, 255, 0.35); pointer-events: none; }
  .head { position: absolute; top: -3px; height: 70px; width: 2px; margin-left: -1px; background: #fff; border-radius: 1px; box-shadow: 0 0 10px rgba(255, 255, 255, 0.7); pointer-events: none; transition: left 0.25s var(--ease); }
  .head.playing { transition: left 0.42s linear; }
  .head b { position: absolute; left: 50%; top: 50%; width: 12px; height: 12px; margin: -6px 0 0 -6px; border-radius: 50%; background: #fff; box-shadow: 0 0 0 4px rgba(255, 255, 255, 0.18), 0 2px 8px rgba(0, 0, 0, 0.5); }
  /* Self-drawing trace: everything waits, paused, until .draw is set. */
  .dim { clip-path: inset(0 100% 0 0); animation: draw var(--draw) linear both paused; }
  @keyframes draw { to { clip-path: inset(0 0 0 0); } }
  .pen { position: absolute; top: 0; left: 0; width: 2px; height: 64px; margin-left: -1px; background: var(--accent); border-radius: 1px; opacity: 0; pointer-events: none; animation: pen var(--draw) linear both paused; }
  @keyframes pen { 0% { left: 0; opacity: 1; } 90% { opacity: 1; } 100% { left: 100%; opacity: 0; } }
  .mark, .ml, .lit, .head { animation: markin 0.3s ease-out both paused; animation-delay: calc(var(--x, 100) * var(--draw) / 100); }
  @keyframes markin { from { opacity: 0; } to { opacity: 1; } }
  .draw .dim, .draw .pen, .draw .mark, .draw .ml, .draw .lit, .draw .head { animation-play-state: running; }
  @media (prefers-reduced-motion: reduce) { .pen { display: none; } .dim { clip-path: none; } }
  .note { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 12px; margin-top: 8px; padding-top: 10px; border-top: 1px solid var(--line); font-size: 12px; line-height: 1.5; color: var(--muted); animation: notein 0.3s var(--ease) both; }
  @keyframes notein { from { opacity: 0; transform: translateY(-4px); } }
  .note b { color: var(--text); font-weight: 600; }
  .exit { min-height: 30px; padding: 4px 12px; }
  @media (max-width: 700px) {
    .scrub { padding: 12px 12px 8px; }
    .top { flex-direction: column; }
    .read { text-align: left; }
    .read .z { display: block; } .read .sep { display: none; }
    .exit { min-height: 44px; }
  }
</style>
