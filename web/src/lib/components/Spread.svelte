<script lang="ts">
  import type { CountryReaction } from '#lib/types.ts';
  import { fillFor, metricText, textOn, Z_STEPS, RAW_STEPS, type Mode } from '#lib/format.ts';
  import { valueOf, type Frame } from '#lib/frame.ts';
  import { TIPS } from '#lib/tips.ts';
  import Tip from './Tip.svelte';

  // Every country as a dot on one line, placed by its value: far left fell the most, far right rose the most.
  // Dots that would overlap stack above and below the line. The dots slide when the window or day changes.
  let { countries, frame, mode, selected, onpick }: {
    countries: CountryReaction[]; frame: Frame; mode: Mode; selected: string; onpick: (code: string) => void;
  } = $props();

  const D = 26, GAP = 2, PAD = 18;
  let width = $state(0);
  const items = $derived(countries.map((c) => ({ c, v: valueOf(frame.get(c.code), mode) })).filter((x): x is { c: CountryReaction; v: number } => x.v != null));
  // The scale is symmetric about zero and never tighter than the top colour step, so calm days look calm.
  const span = $derived(Math.max((mode === 'z' ? Z_STEPS : RAW_STEPS)[3], ...items.map((x) => Math.abs(x.v))) * 1.06);
  const px = (v: number) => PAD + ((v + span) / (2 * span)) * Math.max(0, width - 2 * PAD);
  const placed = $derived.by(() => {
    const out: { code: string; x: number; row: number }[] = [];
    // Biggest movers first, so the extremes sit on the line and the crowded middle stacks.
    for (const it of [...items].sort((a, b) => Math.abs(b.v) - Math.abs(a.v))) {
      const x = px(it.v);
      let row = 0;
      for (let n = 0; n < 40; n++) {
        row = n === 0 ? 0 : n % 2 ? (n + 1) / 2 : -n / 2;
        if (!out.some((o) => o.row === row && Math.abs(o.x - x) < D + GAP)) break;
      }
      out.push({ code: it.c.code, x, row });
    }
    return new Map(out.map((o) => [o.code, o]));
  });
  const rows = $derived.by(() => {
    let up = 0, down = 0;
    for (const o of placed.values()) { up = Math.max(up, o.row); down = Math.min(down, o.row); }
    return { up, down: -down };
  });
  const ROW = D + GAP;
  const mid = $derived(rows.up * ROW + D / 2 + 4);
  const height = $derived(mid + rows.down * ROW + D / 2 + 22);
  const ticks = $derived((mode === 'z' ? [1, 2, 3, 5, 8] : [1.5, 3, 5, 10, 15, 25]).filter((t) => t < span * 0.97));
  const unit = $derived(mode === 'z' ? 'x' : '%');
</script>

<div class="spread">
  <div class="head">
    <span class="label"><Tip text={TIPS.spread}>The spread</Tip></span>
    <span class="hint">{mode === 'z' ? 'every market by how unusual its move is' : 'every market by its percent move'}</span>
  </div>
  <div class="plot" bind:clientWidth={width} style:height="{height}px">
    {#if width}
      <i class="axis" style:top="{mid}px"></i>
      <i class="zero" style:left="{px(0)}px" style:height="{height - 16}px"></i>
      {#each ticks as t}
        {#each [-t, t] as v}
          <i class="tick" style:left="{px(v)}px" style:top="{mid - 3}px"></i>
          <span class="tl" style:left="{px(v)}px" style:top="{height - 14}px">{v > 0 ? '+' : '−'}{t}{unit}</span>
        {/each}
      {/each}
      <span class="tl" style:left="{px(0)}px" style:top="{height - 14}px">0</span>
      <span class="end l" style:top="{height - 14}px">← fell</span>
      <span class="end r" style:top="{height - 14}px">rose →</span>
      {#each items as it (it.c.code)}
        {@const o = placed.get(it.c.code)!}
        <button
          class="bub" class:on={it.c.code === selected} aria-pressed={it.c.code === selected}
          aria-label="{it.c.name} {metricText(frame.get(it.c.code)?.z ?? null, mode, frame.get(it.c.code)?.move ?? null)}"
          title="{it.c.name} {metricText(frame.get(it.c.code)?.z ?? null, mode, frame.get(it.c.code)?.move ?? null)}"
          style:transform="translate({o.x - D / 2}px, {mid - o.row * ROW - D / 2}px)"
          style:background={fillFor(it.v, mode)} style:color={textOn(it.v, mode)}
          onclick={() => onpick(it.c.code)}
        >{it.c.code}</button>
      {/each}
    {/if}
    {#if !items.length}<div class="none">No values at this point yet.</div>{/if}
  </div>
</div>

<style>
  .spread { background: var(--page); border: 1px solid var(--line); border-radius: var(--r); padding: 14px 16px 10px; }
  .head { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 12px; margin-bottom: 10px; }
  .hint { font-size: 12px; color: var(--muted); }
  .plot { position: relative; transition: height 0.4s var(--ease); min-height: 60px; }
  .axis { position: absolute; left: 0; right: 0; height: 1px; background: linear-gradient(90deg, rgba(255, 107, 124, 0.5), rgba(255, 255, 255, 0.14) 50%, rgba(120, 171, 255, 0.5)); transition: top 0.4s var(--ease); }
  .zero { position: absolute; top: 0; width: 0; border-left: 1px dashed var(--outline); }
  .tick { position: absolute; width: 1px; height: 7px; background: var(--outline); transition: left 0.5s var(--ease), top 0.4s var(--ease); }
  .tl, .end { position: absolute; font-family: var(--mono); font-size: 10px; color: var(--muted); white-space: nowrap; transition: left 0.5s var(--ease), top 0.4s var(--ease); }
  .tl { translate: -50% 0; }
  .end.l { left: 0; color: var(--fell); } .end.r { right: 0; color: var(--rose); }
  .bub { position: absolute; left: 0; top: 0; width: 26px; height: 26px; padding: 0; border-radius: 50%; text-align: center; font-family: var(--mono); font-size: 9.5px; font-weight: 600; letter-spacing: -0.02em; box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.18), 0 2px 6px rgba(0, 0, 0, 0.4); transition: transform 0.55s var(--ease), background-color 0.45s ease, color 0.3s ease, box-shadow 0.2s ease, scale 0.18s var(--ease); }
  .bub:hover { scale: 1.22; z-index: 2; box-shadow: 0 6px 16px rgba(0, 0, 0, 0.6); }
  .bub.on { z-index: 1; box-shadow: 0 0 0 2px #fff, 0 0 16px rgba(255, 255, 255, 0.5); }
  .bub:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; z-index: 2; }
  .none { position: absolute; inset: 0; display: grid; place-items: center; font-size: 12px; color: var(--muted); }
  @media (max-width: 700px) { .spread { padding: 12px 12px 8px; } .end { display: none; } }
</style>
