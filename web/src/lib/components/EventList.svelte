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
    {#each shown as e, n (e.id)}
      <button class="card" style:--n={n} class:on={e.id === selected} aria-pressed={e.id === selected} onclick={() => onpick(e.id)}>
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
  .panel { flex: 0 1 270px; min-width: 0; background: var(--panel); border: 1px solid var(--line); border-radius: 6px; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18); padding: 20px; display: flex; flex-direction: column; gap: 12px; }
  @media (min-width: 1000px) {
    .panel { min-height: 0; overflow: hidden; }
    .panel > :global(*) { flex-shrink: 0; }
    .panel > .list { flex: 1 1 0; min-height: 0; overflow-y: auto; padding: 2px 0 18px; -webkit-mask-image: linear-gradient(to bottom, transparent, #000 6px, #000 calc(100% - 18px), transparent); mask-image: linear-gradient(to bottom, transparent, #000 6px, #000 calc(100% - 18px), transparent); }
  }
  @media (max-width: 999px) { .panel { padding: 12px; } .card { padding: 14px; } }
  .search { font: inherit; font-size: 14px; color: var(--text); background: var(--page); border: 1px solid var(--outline); border-radius: 4px; padding: 9px 10px; min-height: 40px; box-sizing: border-box; width: 100%; }
  .search::placeholder { color: var(--muted); }
  .search { transition: border-color 0.18s ease, box-shadow 0.18s ease; }
  .search:focus-visible { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.3); }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chips .seg { padding: 6px 10px; min-height: 32px; }
  .list { display: flex; flex-direction: column; gap: 10px; }
  .card { display: block; width: 100%; padding: 12px; border-radius: 4px; box-sizing: border-box; background: var(--page); border: 1px solid transparent; }
  .card { position: relative; animation: rise 0.35s ease-out both; animation-delay: calc(min(var(--n, 0), 12) * 30ms); }
  .card:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .card:active { transform: scale(0.995); }
  .card.on svg polygon { fill-opacity: 0.55; }
  .card:hover { background: #24262b; border-color: var(--outline); transform: translateY(-1px); box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25); }
  .card.on, .card.on:hover { background: #383b42; border-color: var(--accent); box-shadow: inset 3px 0 0 var(--accent), 0 0 0 1px rgba(59, 130, 246, 0.25); }
  @keyframes rise { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
  @media (prefers-reduced-motion: reduce) { .card { animation: none; } .card:hover { transform: none; } }
  .meta span:last-child { padding: 1px 7px; border: 1px solid var(--line); border-radius: 999px; font-size: 10px; letter-spacing: 0.04em; }
  .meta { align-items: center; display: flex; justify-content: space-between; gap: 8px; font-family: var(--mono); font-size: 11px; color: var(--muted); }
  .row { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-top: 6px; }
  .title { text-wrap: balance; font-family: var(--serif); font-size: 18px; font-weight: 600; line-height: 1.25; }
  .mag { flex: none; display: flex; flex-direction: column; align-items: center; gap: 1px; min-width: 42px; padding: 5px 6px; border-radius: 6px; color: #fff; box-shadow: 0 1px 4px rgba(0, 0, 0, 0.35), inset 0 1px 0 rgba(255, 255, 255, 0.18); }
  .magl { font-family: var(--mono); font-size: 9px; opacity: 0.8; }
  .magv { font-size: 18px; font-weight: 800; letter-spacing: -0.02em; line-height: 1; }
  svg { display: block; width: 100%; height: 24px; margin-top: 8px; }
  .foot { display: block; margin-top: 4px; font-size: 12px; color: var(--muted); }
</style>
