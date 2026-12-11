<script lang="ts">
  import type { EventDetail, EventSummary } from '#lib/types.ts';
  import { getEventCached } from '#lib/api.ts';
  import { fillFor, longDate, pct1, tinyDate, zText, type Mode } from '#lib/format.ts';
  import { closest, patternRows } from '#lib/frame.ts';

  // Every country against every event at the chosen window: one coloured cell each. Rows are ordered from
  // the most shaken on average to the calmest. Clicking a cell opens that event with that country selected.
  let { events, current, selected, win, windowLabel, mode, onopen }: {
    events: EventSummary[]; current: string; selected: string; win: number; windowLabel: string; mode: Mode;
    onopen: (eventId: string, code: string) => void;
  } = $props();

  let details = $state<EventDetail[]>([]);
  let error = $state('');
  let tries = $state(0);
  $effect(() => {
    void tries;
    const ids = events.map((e) => e.id);
    let dead = false;
    error = '';
    Promise.all(ids.map(getEventCached))
      .then((d) => { if (!dead) details = d; })
      .catch((e) => { if (!dead) error = `Could not load every event (${e}).`; });
    return () => { dead = true; };
  });

  const fmt = (v: number | null) => (v == null ? 'n/a' : mode === 'z' ? zText(v) : pct1(v));
  const size = (v: number) => (mode === 'z' ? v.toFixed(1) + 'x' : v.toFixed(1) + '%');
  const rows = $derived([...patternRows(details, win, mode)].sort((a, b) => (b.meanAbs ?? -1) - (a.meanAbs ?? -1)));
  const maxMean = $derived(Math.max(0.0001, ...rows.map((r) => r.meanAbs ?? 0)));
  const top = $derived(rows[0]);
  const calm = $derived([...rows].reverse().find((r) => r.meanAbs != null));
  const me = $derived(rows.find((r) => r.code === selected));
  const near = $derived(closest(rows, selected));
  let hot = $state<{ r: number; c: number } | null>(null);
</script>

<div class="pat">
  {#if error}
    <div class="msg" role="alert">{error} <button class="seg" onclick={() => tries++}>Try again</button></div>
  {:else if !details.length}
    <div class="msg" aria-busy="true">Loading every event…</div>
  {:else}
    <div class="facts">
      {#if top && top.meanAbs != null}
        <div class="fact"><span class="label">Most shaken</span><b>{top.name}</b><small>{size(top.meanAbs)} on average</small></div>
      {/if}
      {#if calm && calm.meanAbs != null && calm.code !== top?.code}
        <div class="fact"><span class="label">Calmest</span><b>{calm.name}</b><small>{size(calm.meanAbs)} on average</small></div>
      {/if}
      {#if me}
        <div class="fact"><span class="label">{me.name}</span><b>fell in {me.fell} of {me.n}</b><small>{near.length ? 'moves most like ' + near.map((x) => x.name).join(', ') : 'events with a value'}</small></div>
      {/if}
    </div>
    <div class="wrap">
      <table>
        <thead>
          <tr>
            <th class="corner"><span class="label">{windowLabel}</span></th>
            {#each details as d, c (d.id)}
              <th class:cur={d.id === current} class:hot={hot?.c === c} title="{d.title} ({longDate(d.date)})"><span>{tinyDate(d.date)}</span></th>
            {/each}
            <th class="avg"><span class="label">Avg size</span></th>
          </tr>
        </thead>
        <tbody>
          {#each rows as r, ri (r.code)}
            <tr class:sel={r.code === selected}>
              <th scope="row" class:hot={hot?.r === ri}>{r.name}</th>
              {#each r.values as v, c}
                <td class:cur={details[c].id === current}>
                  <button
                    class="cell" class:on={details[c].id === current && r.code === selected}
                    style:background={fillFor(v, mode)} style:--d="{(ri + c) * 9}ms"
                    aria-label="{r.name}, {details[c].title}: {fmt(v)}" title="{r.name} · {details[c].title} · {fmt(v)}"
                    onpointerenter={() => (hot = { r: ri, c })} onpointerleave={() => (hot = null)}
                    onclick={() => onopen(details[c].id, r.code)}
                  ></button>
                </td>
              {/each}
              <td class="avg">
                {#if r.meanAbs != null}<div class="ab"><div class="bar"><i style:width="{(r.meanAbs / maxMean) * 100}%"></i></div><span>{size(r.meanAbs)}</span></div>{/if}
              </td>
            </tr>
          {/each}
        </tbody>
      </table>
    </div>
    <p class="note">
      {mode === 'z' ? 'Colour shows how unusual each move was for that country (x its normal swing).' : 'Colour shows the plain percent move.'}
      Rows run from the biggest average size of move to the smallest, whichever direction. "Moves most like" is the correlation of the values in a row with every other row, over only {details.length} events, so treat it as a hint and not a rule. Click a cell to open that event. US-listed ETFs trade in US hours, so Asian and European moves can land a day off.
    </p>
  {/if}
</div>

<style>
  .pat { background: var(--page); border: 1px solid var(--line); border-radius: var(--r); padding: 16px; display: flex; flex-direction: column; gap: 14px; }
  .facts { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 8px; }
  .fact { display: flex; flex-direction: column; gap: 3px; padding: 10px 12px; border-radius: var(--r2); background: rgba(255, 255, 255, 0.03); border: 1px solid var(--line); min-width: 0; }
  .fact b { font-size: 17px; font-weight: 700; letter-spacing: -0.02em; }
  .fact small { font-size: 12px; color: var(--muted); line-height: 1.4; }
  .wrap { overflow-x: auto; }
  table { border-collapse: separate; border-spacing: 2px; width: 100%; min-width: 560px; table-layout: fixed; }
  thead th { height: 64px; vertical-align: bottom; padding: 0 0 4px; font-family: var(--mono); font-size: 9.5px; font-weight: 500; color: var(--muted); }
  thead th span { display: inline-block; white-space: nowrap; }
  thead th:not(.corner):not(.avg) span { writing-mode: vertical-rl; rotate: 180deg; }
  thead th.cur span, thead th.hot span { color: var(--text); }
  thead th.cur { box-shadow: inset 0 -2px 0 var(--accent); }
  .corner { width: 118px; text-align: left; }
  th.avg, td.avg { width: 84px; }
  th.avg { text-align: left; padding-left: 6px; }
  tbody th { text-align: left; font-size: 12px; font-weight: 500; color: var(--soft); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; padding-right: 6px; transition: color 0.15s ease; }
  tbody th.hot, tr.sel th { color: #fff; font-weight: 700; }
  td { padding: 0; height: 20px; }
  .cell { display: block; width: 100%; height: 20px; padding: 0; border-radius: 4px; animation: cellin 0.4s ease-out both; animation-delay: var(--d); transition: background-color 0.45s ease, scale 0.15s var(--ease), box-shadow 0.15s ease; }
  @keyframes cellin { from { opacity: 0; scale: 0.6; } }
  .cell:hover { scale: 1.25; position: relative; z-index: 1; box-shadow: 0 0 0 1.5px #fff, 0 6px 14px rgba(0, 0, 0, 0.6); }
  .cell.on { box-shadow: 0 0 0 2px #fff, 0 0 12px rgba(255, 255, 255, 0.5); position: relative; z-index: 1; }
  .cell:focus-visible { outline: 2px solid var(--accent); outline-offset: 1px; position: relative; z-index: 2; }
  tr.sel td:not(.avg) { box-shadow: 0 -1px 0 rgba(255, 255, 255, 0.35), 0 1px 0 rgba(255, 255, 255, 0.35); }
  td.avg { padding-left: 6px; }
  .ab { display: flex; align-items: center; gap: 6px; }
  .bar { flex: 1; height: 6px; border-radius: 3px; background: rgba(255, 255, 255, 0.05); overflow: hidden; }
  .bar i { display: block; height: 100%; border-radius: 3px; background: linear-gradient(90deg, rgba(255, 255, 255, 0.25), rgba(255, 255, 255, 0.7)); transition: width 0.6s var(--ease); }
  .ab span { flex: none; width: 34px; text-align: right; font-family: var(--mono); font-size: 10px; color: var(--muted); }
  .msg, .note { margin: 0; font-size: 12px; line-height: 1.55; color: var(--muted); }
  @media (max-width: 700px) { .pat { padding: 12px; } .corner { width: 96px; } }
</style>
