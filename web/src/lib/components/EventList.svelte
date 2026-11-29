<script lang="ts">
  import type { EventSummary } from '#lib/types.ts';
  import { envelopePoints, longDate, magColor, pct1 } from '#lib/format.ts';
  import { TIPS } from '#lib/tips.ts';
  import Tip from './Tip.svelte';

  let { events, selected, onpick }: { events: EventSummary[]; selected: string; onpick: (id: string) => void } = $props();
  const cats = ['All', 'Markets', 'Policy', 'Shocks'];
  let cat = $state('All');
  let query = $state('');
  // Matches the title, category or date text (e.g. "tariff", "policy", "2024", "aug").
  const shown = $derived.by(() => {
    const q = query.trim().toLowerCase();
    return events.filter((e) => (cat === 'All' || e.cat === cat) && (!q || `${e.title} ${e.cat} ${e.date} ${longDate(e.date)}`.toLowerCase().includes(q)));
  });
</script>

<aside class="panel">
  <div class="label">World events</div>
  <input class="search" type="search" placeholder="Search events" aria-label="Search events" bind:value={query} autocomplete="off" />
  <div class="chips">
    {#each cats as c}
      <button class="seg" aria-pressed={c === cat} onclick={() => (cat = c)}>{c}</button>
    {/each}
  </div>
  <div class="list">
    {#each shown as e (e.id)}
      <button class="card" class:on={e.id === selected} aria-pressed={e.id === selected} onclick={() => onpick(e.id)}>
        <span class="meta"><span>{longDate(e.date)}</span><span>{e.cat}</span></span>
        <span class="row">
          <span class="title">{e.title}</span>
          <Tip text={TIPS.magnitude}>
            <span class="mag" style:background={magColor(e.level)}>
              <span class="magl">MAG</span><span class="magv">{e.magnitude == null ? 'n/a' : e.magnitude.toFixed(1)}</span>
            </span>
          </Tip>
        </span>
        <svg viewBox="0 0 120 24" preserveAspectRatio="none" aria-hidden="true">
          <polygon points={envelopePoints(e.world_trace, 120, 24, 4)} fill="#FF6B74" fill-opacity="0.35" stroke="#FF6B74" stroke-width="1" vector-effect="non-scaling-stroke" />
        </svg>
        <span class="foot">
          <Tip text={TIPS.fellList}>{e.fell} of {e.countries} fell</Tip>{#if e.largest_fall}{' · '}<Tip text={TIPS.largestFall}>largest fall {e.largest_fall.code} {pct1(e.largest_fall.move)}</Tip>{/if}
        </span>
      </button>
    {:else}
      <div class="empty">No events match "{query}".</div>
    {/each}
  </div>
</aside>

<style>
  .panel { flex: 0 1 270px; min-width: 0; background: var(--panel); border-radius: 4px; padding: 14px; display: flex; flex-direction: column; gap: 12px; }
  @media (min-width: 1000px) {
    .panel { min-height: 0; overflow: hidden; }
    .panel > :global(*) { flex-shrink: 0; }
    .panel > .list { flex: 1 1 0; min-height: 0; overflow-y: auto; }
  }
  @media (max-width: 999px) { .panel { padding: 12px; } .card { padding: 14px; } }
  .search { font: inherit; font-size: 14px; color: var(--text); background: var(--page); border: 1px solid var(--outline); border-radius: 4px; padding: 9px 10px; min-height: 40px; box-sizing: border-box; width: 100%; }
  .search::placeholder { color: var(--muted); }
  .search:focus-visible { outline: 2px solid var(--text); outline-offset: 2px; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chips .seg { padding: 6px 10px; min-height: 32px; }
  .list { display: flex; flex-direction: column; gap: 8px; }
  .card { display: block; width: 100%; padding: 12px; border-radius: 4px; box-sizing: border-box; background: var(--page); border: 1px solid transparent; }
  .card.on { background: #383b42; border-color: var(--accent); }
  .meta { display: flex; justify-content: space-between; gap: 8px; font-family: var(--mono); font-size: 11px; color: var(--muted); }
  .row { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-top: 6px; }
  .title { font-family: var(--serif); font-size: 18px; font-weight: 600; line-height: 1.25; }
  .mag { flex: none; display: flex; flex-direction: column; align-items: center; gap: 1px; min-width: 42px; padding: 5px 6px; border-radius: 4px; color: #fff; }
  .magl { font-family: var(--mono); font-size: 9px; opacity: 0.8; }
  .magv { font-size: 18px; font-weight: 800; letter-spacing: -0.02em; line-height: 1; }
  svg { display: block; width: 100%; height: 24px; margin-top: 8px; }
  .foot { display: block; margin-top: 4px; font-size: 12px; color: var(--muted); }
</style>
