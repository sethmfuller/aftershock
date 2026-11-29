<script lang="ts">
  import type { CountryDetail, CountryReaction, EventDetail } from '#lib/types.ts';
  import { TIPS } from '#lib/tips.ts';
  import Tip from './Tip.svelte';
  import { metricText, pct1, pct2, signedLine, toneFor, type Mode } from '#lib/format.ts';

  let { event, country, detail, failed = '', win, mode, onpick }: {
    onpick: (code: string) => void; event: EventDetail; country: CountryReaction; detail: CountryDetail | null; failed?: string; win: number; mode: Mode;
  } = $props();
  // Shown while the per-country request is pending, or why it failed.
  const pending = $derived(failed || 'Loading…');
  const contrib = $derived(detail?.contributors);
  const expl = $derived(detail?.explanation);
  const fx = $derived(detail?.currency);
  const items = $derived(contrib?.status === 'ok' ? contrib.by_window[win] ?? [] : []);

  const z = $derived(country.z[win]);
  const move = $derived(country.moves[win]);
  const zAbs = $derived(Math.abs(z ?? 0));
  const zLabel = $derived(zAbs < 1 ? 'Normal day' : zAbs < 2 ? 'Notable' : zAbs < 3 ? 'Large' : 'Extreme');
  const zColor = $derived(z == null || zAbs < 1 ? 'var(--soft)' : z < 0 ? 'var(--fell)' : 'var(--rose)');
  const maxZ = $derived(Math.max(3, ...country.trace.map((p) => Math.abs(p.z ?? 0))));
  const evIdx = $derived(country.trace.findIndex((p) => p.offset === 0));
</script>

<aside class="panel">
  <label class="pick">
    <span class="label">Jump to country</span>
    <select value={country.code} onchange={(e) => onpick(e.currentTarget.value)}>
      {#each [...event.countries].sort((a, b) => a.name.localeCompare(b.name)) as c (c.code)}
        <option value={c.code}>{c.name}</option>
      {/each}
    </select>
  </label>
  <div class="top">
    <div>
      <h2>{country.name}</h2>
      <div class="label"><Tip text={TIPS.etf}>Tracked through {country.etf}</Tip></div>
    </div>
    <div class="move" style:color={toneFor(move)}>{move == null ? 'n/a' : pct2(move)}</div>
  </div>

  <div class="box">
    <div class="rowb"><span class="label"><Tip text={TIPS.howUnusual}>How unusual</Tip></span><span class="mono" style:color={zColor}>{z == null ? '' : zLabel}</span></div>
    <div class="zbig" style:color={zColor}>{z == null ? 'n/a' : zAbs.toFixed(1) + 'x'} <small><Tip text={TIPS.normalSwing}>a normal swing</Tip></small></div>
    <div class="gauge"><div class="needle" style:left="{Math.min(zAbs / 4, 1) * 100}%" style:background={zColor}></div></div>
    <div class="ticks"><span>0</span><span>1x</span><span>2x</span><span>3x</span><span>4x+</span></div>
    {#if country.vol}
      <p class="small">{country.name} normally moves about ±{country.vol.toFixed(1)}% on a typical day (trailing year before the event), so a bigger gap from normal means a bigger surprise.</p>
    {/if}
  </div>

  <div>
    <div class="label mb"><Tip text={TIPS.reaction}>Reaction over time</Tip></div>
    <div class="spark">
      <svg viewBox="0 0 300 70" preserveAspectRatio="none" role="img" aria-label="Daily size of move around the event, relative to normal">
        <line x1="0" y1="35" x2="300" y2="35" stroke="#3A3D44" vector-effect="non-scaling-stroke" />
        {#if evIdx > 0}
          <line x1={(evIdx / (country.trace.length - 1)) * 300} y1="0" x2={(evIdx / (country.trace.length - 1)) * 300} y2="70" stroke="#4A4D55" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" />
        {/if}
        <polyline points={signedLine(country.trace, 300, 70, maxZ)} fill="none" stroke={toneFor(move)} stroke-width="1.5" vector-effect="non-scaling-stroke" />
      </svg>
    </div>
    <div class="bars">
      {#each event.windows as w, i}
        <div class="bar">
          <span class="mono" style:color={toneFor(country.moves[i])}>{metricText(country.z[i], mode, country.moves[i])}</span>
          <span class="small">{w}</span>
        </div>
      {/each}
    </div>
  </div>

  {#if fx?.status === 'ok'}
    <div class="sec">
      <div class="label mb"><Tip text={TIPS.currency}>{fx.code} against the US dollar</Tip></div>
      <div class="bars">
        {#each event.windows as w, i}
          <div class="bar">
            <span class="mono" style:color={toneFor(fx.moves[i])}>{metricText(fx.z[i], mode, fx.moves[i])}</span>
            <span class="small">{w}</span>
          </div>
        {/each}
      </div>
      {#if fx.vol}<p class="small">The {fx.code} normally moves about ±{fx.vol.toFixed(1)}% on a typical day. {fx.detail}</p>{/if}
    </div>
  {:else if fx}
    <div class="sec">
      <div class="label mb"><Tip text={TIPS.currency}>Currency</Tip></div>
      <div class="empty">{fx.detail}</div>
    </div>
  {/if}

  <details class="sec fold">
    <summary class="rowb">
      <span class="label"><Tip text={TIPS.why}>Why it moved</Tip></span>
      <span class="chip">{expl?.status === 'ok' ? expl.label : 'Not available'}</span>
    </summary>
    {#if expl?.status === 'ok'}
      <p class="why">{expl.text}</p>
      {#if expl.cited_sources.length}
        <p class="small">Based on: {#each expl.cited_sources as i, n}{#if event.sources[i]}{n ? '; ' : ''}<a href={event.sources[i].url} target="_blank" rel="noopener noreferrer">{event.sources[i].outlet}</a>{/if}{/each}. About the event day, not later windows.</p>
      {/if}
      <p class="small">{expl.detail} Model: {expl.model}.</p>
    {:else if expl?.status === 'hidden'}
      <div class="empty">{expl.detail}</div>
    {:else}
      <div class="empty">{expl?.detail ?? pending} Nothing is stated as a cause without evidence.</div>
    {/if}
  </details>

  <details class="sec fold">
    <summary class="rowb"><span class="label"><Tip text={TIPS.contributors}>Biggest contributors</Tip></span></summary>
    {#if contrib?.status === 'ok' && items.length}
      {#each items as it}
        <div class="player">
          <span>{it.name} <span class="small">{it.weight.toFixed(1)}% of fund · {pct1(it.move)}</span></span>
          <span class="mono pts" style:color={toneFor(it.contribution)}>{it.contribution >= 0 ? '+' : '-'}{Math.abs(it.contribution).toFixed(2)} pts</span>
        </div>
      {/each}
      <p class="small">Fund weight × company move, in percentage points of the fund. Companies with price data cover {contrib.covered_weight.toFixed(0)}% of the fund. Holdings as of {contrib.as_of ?? 'an unknown date'}, from {contrib.source}. {contrib.detail}</p>
    {:else if contrib?.status === 'ok'}
      <div class="empty">No company price data for this window.</div>
    {:else if contrib?.status === 'hidden'}
      <div class="empty">{contrib.detail}</div>
    {:else}
      <div class="empty">{contrib?.detail ?? pending} Company contributions need both the fund's holdings and the companies' own price history.</div>
    {/if}
  </details>

  <details class="sec fold">
    <summary class="rowb"><span class="label">Sources</span></summary>
    {#each event.sources as src}
      <a class="src" href={src.url} target="_blank" rel="noopener noreferrer">
        <span class="srct">{src.title}</span>
        <span class="small">{src.outlet}{src.date ? ' · ' + src.date : ''}{src.checked ? '' : ' · not yet checked'}</span>
      </a>
    {:else}
      <div class="empty">No sources have been added for this event yet.</div>
    {/each}
    <p class="small">Event-level coverage, not specific to {country.name}. Price data: Yahoo Finance daily history, via {country.etf}.</p>
  </details>
</aside>

<style>
  .panel { flex: 0 1 310px; min-width: 0; background: var(--panel); border: 1px solid var(--line); border-radius: 6px; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.18); padding: 20px; display: flex; flex-direction: column; gap: 16px; }
  @media (min-width: 1000px) {
    .panel { overflow-y: auto; min-height: 0; }
    .panel > :global(*) { flex-shrink: 0; }
  }
  .pick { display: flex; flex-direction: column; gap: 4px; }
  select { font: inherit; font-size: 14px; color: var(--text); background-color: var(--page); border: 1px solid var(--outline); border-radius: 4px; padding: 9px 10px; min-height: 40px; }
  select { transition: border-color 0.18s ease, box-shadow 0.18s ease; }
  select:hover { border-color: var(--soft); }
  select:focus-visible { outline: none; border-color: var(--accent); box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.3); }
  .top { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; padding-top: 4px; }
  h2 { margin: 0 0 4px; font-weight: 800; font-size: 28px; letter-spacing: -0.03em; line-height: 1.1; }
  .move { font-family: var(--mono); font-weight: 500; font-size: 22px; }
  .box { background: var(--page); border: 1px solid var(--line); border-radius: 6px; padding: 12px; }
  .rowb { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
  .mono { font-family: var(--mono); font-size: 12px; }
  .zbig { margin-top: 6px; font-weight: 800; font-size: 30px; letter-spacing: -0.03em; }
  .zbig small { font-size: 13px; font-weight: 500; letter-spacing: 0; color: var(--muted); }
  .gauge { position: relative; height: 8px; margin-top: 10px; background: linear-gradient(90deg, rgba(111, 168, 255, 0.18), var(--tile) 25%, var(--tile) 50%, rgba(255, 107, 116, 0.28)); border-radius: 4px; }
  .needle { position: absolute; top: -3px; bottom: -3px; width: 3px; margin-left: -1px; border-radius: 1px; box-shadow: 0 0 8px rgba(255, 255, 255, 0.35); transition: left 0.5s cubic-bezier(0.2, 0.8, 0.2, 1), background-color 0.3s ease; }
  .ticks { display: flex; justify-content: space-between; margin-top: 4px; font-family: var(--mono); font-size: 10px; color: var(--muted); }
  .small { margin: 8px 0 0; font-size: 12px; line-height: 1.5; color: var(--muted); }
  .bar .small { margin: 0; font-size: 11px; }
  .mb { margin-bottom: 6px; }
  .spark { position: relative; height: 70px; background: var(--page); border: 1px solid var(--line); border-radius: 6px; }
  .spark svg { position: absolute; inset: 0; width: 100%; height: 100%; }
  .bars { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; margin-top: 8px; }
  .bar .mono { font-size: 13px; font-weight: 500; }
  .bar { display: flex; flex-direction: column; gap: 2px; }
  .sec { border-top: 1px solid var(--line); padding-top: 12px; }
  .chip { padding: 2px 9px; border-radius: 999px; border: 1px solid var(--outline); font-family: var(--mono); font-size: 11px; color: var(--soft); }
  .player { display: flex; justify-content: space-between; gap: 8px; padding: 6px 0; font-size: 14px; border-bottom: 1px solid rgba(255, 255, 255, 0.04); }
  .player:last-child { border-bottom: 0; }
  .pts { white-space: nowrap; flex: none; }
  .src { display: block; padding: 8px 10px; border: 1px solid var(--outline); border-radius: 4px; margin-bottom: 6px; text-decoration: none; color: var(--text); }
  .src { transition: border-color 0.18s ease, background-color 0.18s ease; }
  .src:hover { border-color: var(--accent); background: rgba(59, 130, 246, 0.07); }
  .srct { display: block; font-size: 13px; line-height: 1.4; }
  .src .small { margin: 2px 0 0; }
  @media (max-width: 700px) {
    .panel { padding: 12px; }
    h2 { font-size: 24px; }
    .player { padding: 9px 0; }
    .src { padding: 12px; }
  }
  .why { text-wrap: pretty; margin: 0; font-size: 15px; line-height: 1.6; }
  .small a { color: var(--rose); }
  .sec .rowb { margin-bottom: 8px; }
  /* Collapsible sections: closed until opened; the chevron turns when open. */
  .fold > summary { margin-inline: -6px; padding: 4px 6px; border-radius: 4px; transition: background-color 0.18s ease; }
  .fold > summary:hover { background: rgba(255, 255, 255, 0.04); }
  .fold > summary { list-style: none; cursor: pointer; align-items: center; margin-bottom: 0; }
  .fold > summary::-webkit-details-marker { display: none; }
  .fold > summary:hover .label { color: var(--text); }
  .fold > summary::after { content: '▸'; transition: color 0.18s ease; color: var(--muted); font-size: 12px; margin-left: auto; padding-left: 8px; }
  .fold[open] > summary { margin-bottom: 8px; }
  .fold[open] > summary::after { content: '▾'; }
  .fold > summary .chip { margin-left: auto; }
  .fold > summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
</style>
