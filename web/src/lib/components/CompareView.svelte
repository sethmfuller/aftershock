<script lang="ts">
  import type { EventDetail, EventSummary } from '#lib/types.ts';
  import type { Holding } from '#lib/portfolio.ts';
  import { getEventCached } from '#lib/api.ts';
  import { longDate, magColor, pct1, toneFor, zText, type Mode } from '#lib/format.ts';
  import { rowFor, summarise, type Subject } from '#lib/compare.ts';

  let { events, current, selected, win, windowLabel, mode, mix, useMix, onsubject, onevent }: {
    events: EventSummary[]; current: string; selected: string; win: number; windowLabel: string; mode: Mode;
    mix: Holding[]; useMix: boolean; onsubject: (v: string) => void; onevent: (id: string) => void;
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

  const mixOn = $derived(useMix && mix.length > 0);
  const subject = $derived<Subject>(mixOn ? { kind: 'mix', mix } : { kind: 'country', code: selected });
  // A mix has only % moves, so the measure falls back to % move for it.
  const shownMode = $derived<Mode>(mixOn ? 'raw' : mode);
  const rows = $derived(details.map((d) => rowFor(d, subject, win, shownMode)));
  const sum = $derived(summarise(rows));
  const max = $derived(Math.max(3, ...rows.map((r) => Math.abs(r.value ?? 0))));
  const names = $derived(details[0]?.countries.map((c) => ({ code: c.code, name: c.name })).sort((a, b) => a.name.localeCompare(b.name)) ?? []);
  const who = $derived(mixOn ? 'Your portfolio' : names.find((n) => n.code === selected)?.name ?? selected);
  const fmt = (v: number | null) => (v == null ? 'n/a' : shownMode === 'z' ? zText(v) : pct1(v));
</script>

<div class="cmp">
  <div class="top">
    <label class="pick">
      <span class="label">Compare</span>
      <select value={mixOn ? '__mix' : selected} onchange={(e) => onsubject(e.currentTarget.value)}>
        {#if mix.length}<option value="__mix">Your portfolio</option>{/if}
        {#each names as n (n.code)}<option value={n.code}>{n.name}</option>{/each}
      </select>
    </label>
    <span class="label">across every event, at {windowLabel}</span>
  </div>

  {#if error}
    <div class="msg" role="alert">{error} <button class="seg" onclick={() => tries++}>Try again</button></div>
  {:else if !details.length}
    <div class="msg" aria-busy="true">Loading every event…</div>
  {:else}
    <p class="sum">
      {#if sum.n}
        <b>{who}</b> fell in <b style:color="var(--fell)">{sum.fell} of {sum.n}</b> events
        · median <b class="mono" style:color={toneFor(sum.median)}>{fmt(sum.median)}</b>
        · average <b class="mono" style:color={toneFor(sum.mean)}>{fmt(sum.mean)}</b>
        {#if sum.n < rows.length}<span class="muted">({rows.length - sum.n} recent {rows.length - sum.n === 1 ? 'event has' : 'events have'} no value at this window yet)</span>{/if}
      {:else}
        No event has a value for {who} at {windowLabel} yet.
      {/if}
    </p>
    <ul class="rows" aria-label="{who} across events">
      {#each rows as r (r.id)}
        <li>
          <button class="row" class:on={r.id === current} aria-pressed={r.id === current} onclick={() => onevent(r.id)}>
            <span class="date">{longDate(r.date)}</span>
            <span class="title">{r.title}</span>
            <span class="mag" style:background={magColor(events.find((e) => e.id === r.id)?.level ?? null)} aria-hidden="true">{r.magnitude == null ? '' : r.magnitude.toFixed(1)}</span>
            <span class="bar" aria-hidden="true">
              <i class="mid"></i>
              {#if r.value != null}
                <i class="fill" style:left={r.value < 0 ? `${50 - (Math.abs(r.value) / max) * 50}%` : '50%'} style:width="{(Math.abs(r.value) / max) * 50}%" style:background={toneFor(r.value)}></i>
              {/if}
            </span>
            <span class="val mono" style:color={r.value == null ? 'var(--muted)' : toneFor(r.value)}>
              {fmt(r.value)}{#if shownMode === 'z' && r.move != null}<small>{pct1(r.move)}</small>{/if}
            </span>
          </button>
        </li>
      {/each}
    </ul>
    <p class="note">{mixOn ? 'Weighted % move of your mix, using the weights you set, at the same window for every event.' : shownMode === 'z' ? 'Size of the move compared with this country\'s normal swing (x), with the plain % move beside it.' : 'Plain % move of the country\'s ETF.'} Click an event to open it. US-listed ETFs trade in US hours, so Asian and European moves can land a day off.</p>
  {/if}
</div>

<style>
  .cmp { background: var(--page); border: 1px solid var(--line); border-radius: var(--r); padding: 16px; display: flex; flex-direction: column; gap: 12px; }
  .top { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
  .pick { display: flex; align-items: center; gap: 8px; }
  select { background-color: var(--raise); color: var(--text); border: 1px solid var(--outline); border-radius: 999px; padding: 6px 14px; font: inherit; font-size: 14px; font-weight: 600; min-height: 34px; }
  .sum { margin: 0; font-size: 15px; line-height: 1.6; text-wrap: pretty; }
  .muted { color: var(--muted); font-size: 12px; }
  .mono { font-family: var(--mono); font-weight: 500; }
  .rows { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; }
  li { animation: rowin 0.4s var(--ease) both; }
  li:nth-child(n + 2) { animation-delay: 30ms; } li:nth-child(n + 4) { animation-delay: 60ms; } li:nth-child(n + 6) { animation-delay: 90ms; } li:nth-child(n + 8) { animation-delay: 120ms; } li:nth-child(n + 10) { animation-delay: 150ms; } li:nth-child(n + 12) { animation-delay: 180ms; }
  @keyframes rowin { from { opacity: 0; transform: translateX(-6px); } }
  .row { width: 100%; display: grid; grid-template-columns: 88px minmax(0, 1.5fr) 38px minmax(70px, 1fr) 76px; align-items: center; gap: 10px; padding: 8px 10px; border-radius: var(--r2); background: transparent; border: 1px solid transparent; text-align: left; color: var(--text); }
  .row:hover { background: rgba(255, 255, 255, 0.05); }
  .row.on { border-color: rgba(76, 139, 255, 0.7); background: rgba(76, 139, 255, 0.1); box-shadow: inset 3px 0 0 var(--accent); }
  .date { font-family: var(--mono); font-size: 10px; color: var(--muted); }
  .title { font-size: 13px; line-height: 1.3; min-width: 0; }
  .mag { font-family: var(--mono); font-size: 10px; font-weight: 600; color: #fff; text-align: center; border-radius: 999px; padding: 2px 0; }
  .bar { position: relative; height: 14px; }
  .bar .mid { position: absolute; left: 50%; top: 0; bottom: 0; border-left: 1px solid var(--outline); }
  .bar .fill { position: absolute; top: 3px; height: 8px; border-radius: 4px; transition: left 0.5s var(--ease), width 0.5s var(--ease), background-color 0.3s ease; box-shadow: 0 0 10px -2px currentColor; }
  .val { text-align: right; font-size: 12px; white-space: nowrap; }
  .val small { display: block; font-size: 10px; color: var(--muted); }
  .msg, .note { margin: 0; font-size: 12px; line-height: 1.5; color: var(--muted); }
  @media (max-width: 700px) {
    .cmp { padding: 12px; }
    .row { grid-template-columns: minmax(0, 1fr) 70px; grid-template-areas: 'date val' 'title val' 'bar bar'; row-gap: 4px; }
    .date { grid-area: date; } .title { grid-area: title; } .val { grid-area: val; } .bar { grid-area: bar; } .mag { display: none; }
  }
</style>
