<script lang="ts">
  import type { CountryReaction } from '#lib/types.ts';
  import { fillFor, metricText, textOn, pct2, type Mode } from '#lib/format.ts';
  import { TILE_POS } from '#lib/layout.ts';
  import { valueOf, type Frame } from '#lib/frame.ts';

  let { countries, frame, mode, selected, onpick }: {
    countries: CountryReaction[]; frame: Frame; mode: Mode; selected: string; onpick: (code: string) => void;
  } = $props();
</script>

<div class="wrap">
  <div class="grid">
    {#each countries as c, i (c.code)}
      {@const pos = TILE_POS[c.code]}
      {@const cell = frame.get(c.code)}
      {@const v = valueOf(cell, mode)}
      {#if pos}
        <button
          class="tile" aria-pressed={c.code === selected}
          aria-label="{c.name}, {cell?.move == null ? 'n/a' : pct2(cell.move)}"
          style:grid-column={pos[0] + 1} style:grid-row={pos[1] + 1} style:--i={i}
          style:background={fillFor(v, mode)} style:color={textOn(v, mode)}
          onclick={() => onpick(c.code)}
        >
          <span class="code">{c.code}</span>
          <span class="val">{metricText(cell?.z ?? null, mode, cell?.move ?? null)}</span>
        </button>
      {/if}
    {/each}
  </div>
</div>

<style>
  .wrap { background: var(--page); border: 1px solid var(--line); border-radius: var(--r); padding: 16px; overflow-x: auto; }
  .grid { display: grid; grid-template-columns: repeat(14, minmax(0, 1fr)); gap: 5px; }
  .tile { aspect-ratio: 1 / 1.25; border-radius: 8px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; padding: 0; text-align: center; position: relative; box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12); transition: background-color 0.45s ease, color 0.35s ease, transform 0.18s var(--ease), filter 0.15s ease, box-shadow 0.2s ease; animation: pop 0.45s var(--ease) both; animation-delay: calc(var(--i) * 18ms); }
  @keyframes pop { from { opacity: 0; transform: scale(0.8); } }
  .tile:hover { transform: scale(1.12); filter: brightness(1.15); z-index: 1; box-shadow: 0 8px 18px rgba(0, 0, 0, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.2); }
  .tile:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; z-index: 2; }
  .tile[aria-pressed='true'] { outline: 2px solid #fff; outline-offset: 1px; box-shadow: 0 0 18px rgba(255, 255, 255, 0.35); z-index: 1; }
  .code { font-family: var(--mono); font-weight: 600; font-size: 12px; }
  .val { font-family: var(--mono); font-size: 9.5px; opacity: 0.92; }
  @media (max-width: 700px) { .wrap { padding: 12px; } .grid { min-width: 560px; } .val { font-size: 10px; } }
</style>
