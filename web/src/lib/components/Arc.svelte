<script lang="ts">
  import type { Snippet } from 'svelte';

  // A 240-degree dial: a dim track, a coloured sweep for `frac` (0 to 1) and optional tick marks.
  let { frac, color, ticks = [], children }: { frac: number; color: string; ticks?: number[]; children?: Snippet } = $props();
  const R = 42;
  const pt = (f: number, r: number) => {
    const a = ((150 + 240 * f) * Math.PI) / 180;
    return [50 + r * Math.cos(a), 50 + r * Math.sin(a)];
  };
  const D = `M ${pt(0, R).join(' ')} A ${R} ${R} 0 1 1 ${pt(1, R).join(' ')}`;
  const f = $derived(Math.max(0, Math.min(1, frac)));
</script>

<div class="arc">
  <svg viewBox="0 0 100 78" aria-hidden="true">
    <path d={D} class="track" pathLength="100" />
    <path d={D} class="sweep" pathLength="100" stroke={color} style:stroke-dasharray="{f * 100} 100" style:filter="drop-shadow(0 0 5px {color})" />
    {#each ticks as t}
      {@const a = pt(t, R - 7)}{@const b = pt(t, R - 11)}
      <line x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} class="tick" />
    {/each}
  </svg>
  <div class="mid">{@render children?.()}</div>
</div>

<style>
  .arc { position: relative; width: 100%; }
  svg { display: block; width: 100%; overflow: visible; }
  path { fill: none; stroke-width: 6; stroke-linecap: round; }
  .track { stroke: rgba(255, 255, 255, 0.08); }
  .sweep { transition: stroke-dasharray 0.9s cubic-bezier(0.2, 0.8, 0.2, 1), stroke 0.4s ease; }
  .tick { stroke: rgba(255, 255, 255, 0.28); stroke-width: 1; stroke-linecap: round; }
  .mid { position: absolute; left: 0; right: 0; top: 30%; display: flex; flex-direction: column; align-items: center; text-align: center; }
</style>
