<script lang="ts">
  import type { CountryReaction } from '#lib/types.ts';
  import { fillFor, metricText, textOn, pct2, type Mode } from '#lib/format.ts';
  import { TILE_POS } from '#lib/layout.ts';

  let { countries, win, mode, selected, onpick }: {
    countries: CountryReaction[]; win: number; mode: Mode; selected: string; onpick: (code: string) => void;
  } = $props();
  const value = (c: CountryReaction) => (mode === 'z' ? c.z[win] : c.moves[win]);
</script>

<div class="wrap">
  <div class="grid">
    {#each countries as c (c.code)}
      {@const pos = TILE_POS[c.code]}
      {#if pos}
        <button
          class="tile" aria-pressed={c.code === selected}
          aria-label="{c.name}, {c.moves[win] == null ? 'n/a' : pct2(c.moves[win])}"
          style:grid-column={pos[0] + 1} style:grid-row={pos[1] + 1}
          style:background={fillFor(value(c), mode)} style:color={textOn(value(c), mode)}
          style:outline={c.code === selected ? '2px solid #F2F3F5' : 'none'}
          onclick={() => onpick(c.code)}
        >
          <span class="code">{c.code}</span>
          <span class="val">{metricText(c.z[win], mode, c.moves[win])}</span>
        </button>
      {/if}
    {/each}
  </div>
</div>

<style>
  .wrap { background: var(--page); border-radius: 4px; padding: 10px; overflow-x: auto; }
  @media (max-width: 700px) { .grid { min-width: 560px; } .val { font-size: 10px; } }
  .grid { display: grid; grid-template-columns: repeat(14, minmax(0, 1fr)); gap: 4px; }
  .tile { aspect-ratio: 1 / 1.3; border-radius: 3px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 1px; padding: 0; text-align: center; }
  .code { font-family: var(--mono); font-weight: 600; font-size: 12px; }
  .val { font-family: var(--mono); font-size: 9px; }
</style>
