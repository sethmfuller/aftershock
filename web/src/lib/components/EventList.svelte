<script lang="ts">
  import type { EventSummary } from '#lib/types.ts';
  import { envelopePoints, longDate, magColor, pct1 } from '#lib/format.ts';
  import { TIPS } from '#lib/tips.ts';
  import Tip from './Tip.svelte';

  let { events, selected, onpick, onpeek }: { events: EventSummary[]; selected: string; onpick: (id: string) => void; onpeek?: (id: string) => void } = $props();
  const cats = ['All', 'Markets', 'Policy', 'Shocks'];
  let cat = $state('All');
  let query = $state('');
  let sort = $state<'date' | 'mag'>('date');
  // Matches the title, category or date text (e.g. "tariff", "policy", "2024", "aug").
  const shown = $derived.by(() => {
    const q = query.trim().toLowerCase();
    const list = events.filter((e) => (cat === 'All' || e.cat === cat) && (!q || `${e.title} ${e.cat} ${e.date} ${longDate(e.date)}`.toLowerCase().includes(q)));
    return sort === 'mag' ? [...list].sort((a, b) => (b.magnitude ?? 0) - (a.magnitude ?? 0)) : list;
  });
</script>

<aside class="panel">
  <div class="top">
    <div class="label">World events <span class="count">{shown.length}</span></div>
    <button class="sort" aria-label="Sort events by {sort === 'date' ? 'magnitude' : 'date'}" onclick={() => (sort = sort === 'date' ? 'mag' : 'date')}>
      {sort === 'date' ? 'Newest first' : 'Strongest first'}
      <svg viewBox="0 0 10 12" width="9" height="11" aria-hidden="true"><path d="M5 1v10M1.5 7.5 5 11l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" /></svg>
    </button>
  </div>
  <div class="find">
    <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true"><circle cx="7" cy="7" r="4.6" fill="none" stroke="currentColor" stroke-width="1.5" /><path d="m10.6 10.6 3.4 3.4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" /></svg>
    <input class="search" type="search" placeholder="Search events" aria-label="Search events" bind:value={query} autocomplete="off" />
  </div>
  <div class="chips">
    {#each cats as c}
      <button class="seg" aria-pressed={c === cat} onclick={() => (cat = c)}>{c}</button>
    {/each}
  </div>
  <div class="list">
    {#each shown as e, n (e.id)}
      <button class="card" style:--n={n} style:--mag={magColor(e.level)} class:on={e.id === selected} aria-pressed={e.id === selected}
        onclick={() => onpick(e.id)} onpointerenter={() => onpeek?.(e.id)} onfocus={() => onpeek?.(e.id)}>
        <span class="meta"><span>{longDate(e.date)}</span><span>{e.cat}</span></span>
        <span class="row">
          <span class="title">{e.title}</span>
          <Tip text={TIPS.magnitude}>
            <span class="mag" style:--f={((e.magnitude ?? 0) / 10) * 100 + '%'}>
              <span class="magv">{e.magnitude == null ? 'n/a' : e.magnitude.toFixed(1)}</span>
              <span class="magl">{e.level ?? 'MAG'}</span>
            </span>
          </Tip>
        </span>
        <svg viewBox="0 0 120 24" preserveAspectRatio="none" aria-hidden="true">
          <polygon points={envelopePoints(e.world_trace, 120, 24, 4)} vector-effect="non-scaling-stroke" />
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
  .panel { flex: 0 1 304px; min-width: 0; background: linear-gradient(180deg, rgba(255, 255, 255, 0.035), rgba(255, 255, 255, 0.012)), var(--panel); border: 1px solid var(--line); border-radius: var(--r); box-shadow: 0 20px 50px rgba(0, 0, 0, 0.35); padding: 18px; display: flex; flex-direction: column; gap: 12px; }
  @media (min-width: 1000px) {
    .panel { min-height: 0; overflow: hidden; }
    .panel > :global(*) { flex-shrink: 0; }
    .panel > .list { flex: 1 1 0; min-height: 0; overflow-y: auto; margin: 0 -6px; padding: 4px 6px 22px; -webkit-mask-image: linear-gradient(to bottom, transparent, #000 8px, #000 calc(100% - 26px), transparent); mask-image: linear-gradient(to bottom, transparent, #000 8px, #000 calc(100% - 26px), transparent); }
  }
  .top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
  .count { margin-left: 6px; padding: 1px 7px; border-radius: 999px; background: rgba(255, 255, 255, 0.07); color: var(--soft); letter-spacing: 0; }
  .sort { display: inline-flex; align-items: center; gap: 5px; padding: 4px 8px; border-radius: 999px; background: transparent; font-family: var(--mono); font-size: 10.5px; color: var(--muted); }
  .sort:hover { color: var(--text); background: rgba(255, 255, 255, 0.06); }
  .find { position: relative; color: var(--muted); }
  .find svg { position: absolute; left: 13px; top: 50%; translate: 0 -50%; pointer-events: none; }
  .search { font: inherit; font-size: 14px; color: var(--text); background: rgba(255, 255, 255, 0.04); border: 1px solid var(--line); border-radius: 999px; padding: 9px 12px 9px 36px; min-height: 40px; box-sizing: border-box; width: 100%; }
  .search::placeholder { color: var(--muted); }
  .search:hover { border-color: var(--outline); }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chips .seg { padding: 5px 11px; min-height: 30px; font-size: 11.5px; }
  .list { display: flex; flex-direction: column; gap: 8px; }
  .card { position: relative; display: block; flex: none; width: 100%; padding: 13px 13px 11px 16px; border-radius: 12px; box-sizing: border-box; background: rgba(255, 255, 255, 0.025); border: 1px solid var(--line); overflow: hidden; animation: rise 0.45s var(--ease) both; animation-delay: calc(min(var(--n, 0), 12) * 35ms); }
  /* A bar in the magnitude colour runs down the card's left edge and lights up when it is the open event. */
  .card::before { content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 3px; background: var(--mag); opacity: 0.55; transition: opacity 0.25s ease, width 0.25s var(--ease), box-shadow 0.25s ease; }
  .card:hover { background: rgba(255, 255, 255, 0.06); border-color: var(--outline); transform: translateY(-2px); box-shadow: 0 10px 24px rgba(0, 0, 0, 0.35); }
  .card:hover::before { opacity: 1; }
  .card:active { transform: scale(0.99); }
  .card:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .card.on, .card.on:hover { background: linear-gradient(120deg, rgba(76, 139, 255, 0.16), rgba(76, 139, 255, 0.04) 60%), rgba(255, 255, 255, 0.04); border-color: rgba(76, 139, 255, 0.65); box-shadow: 0 0 0 1px rgba(76, 139, 255, 0.2), 0 12px 30px -8px rgba(59, 130, 246, 0.45); }
  .card.on::before { opacity: 1; width: 4px; box-shadow: 0 0 14px var(--mag); }
  @keyframes rise { from { opacity: 0; transform: translateY(10px); } }
  .meta { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-family: var(--mono); font-size: 10.5px; letter-spacing: 0.04em; color: var(--muted); }
  .meta span:last-child { padding: 1px 8px; border: 1px solid var(--line); border-radius: 999px; font-size: 10px; }
  .row { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-top: 7px; }
  .title { text-wrap: balance; font-family: var(--serif); font-size: 21px; font-weight: 400; line-height: 1.12; letter-spacing: 0.005em; }
  /* Magnitude as a ring that fills in proportion to the score out of 10. */
  .mag { flex: none; position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center; width: 50px; height: 50px; border-radius: 50%; background: conic-gradient(from 210deg, var(--mag) 0 calc(var(--f) * 0.8333), rgba(255, 255, 255, 0.08) calc(var(--f) * 0.8333) 83.33%, transparent 83.33%); }
  .mag::before { content: ''; position: absolute; inset: 4px; border-radius: 50%; background: #10141d; }
  .magv, .magl { position: relative; }
  .magv { font-size: 16px; font-weight: 700; letter-spacing: -0.03em; line-height: 1; }
  .magl { margin-top: 2px; font-family: var(--mono); font-size: 7px; letter-spacing: 0.06em; text-transform: uppercase; color: var(--muted); }
  .card > svg { display: block; width: 100%; height: 22px; margin-top: 8px; }
  .card polygon { fill: var(--mag); fill-opacity: 0.3; stroke: var(--mag); stroke-width: 1; transition: fill-opacity 0.25s ease; }
  .card:hover polygon, .card.on polygon { fill-opacity: 0.6; }
  .foot { display: block; margin-top: 5px; font-size: 11.5px; color: var(--muted); }
  @media (max-width: 999px) { .panel { padding: 14px; } .card { padding: 15px 14px 13px 18px; } .title { font-size: 23px; } }
</style>
