<script lang="ts">
  import type { CountryDetail, CountryReaction, EventDetail } from '#lib/types.ts';
  import { TIPS } from '#lib/tips.ts';
  import Tip from './Tip.svelte';
  import Num from './Num.svelte';
  import Arc from './Arc.svelte';
  import { metricText, ordinal, pct1, pct2, shortDate, toneFor, zText, type Mode } from '#lib/format.ts';
  import { rankFromBottom, recovery, valueOf, WIN_OFFSETS, type Cell, type Frame } from '#lib/frame.ts';

  let { event, country, detail, failed = '', win, mode, frame, offset, replaying, when, onpick }: {
    onpick: (code: string) => void; event: EventDetail; country: CountryReaction; detail: CountryDetail | null; failed?: string; win: number; mode: Mode;
    /** What the map shows now (a window or a replay day): values, its trading-day offset and its label. */
    frame: Frame; offset: number; replaying: boolean; when: string;
  } = $props();
  // Shown while the per-country request is pending, or why it failed.
  const pending = $derived(failed || 'Loading…');
  const contrib = $derived(detail?.contributors);
  const expl = $derived(detail?.explanation);
  const fx = $derived(detail?.currency);
  const items = $derived(contrib?.status === 'ok' ? contrib.by_window[win] ?? [] : []);
  const maxPts = $derived(Math.max(0.0001, ...items.map((it) => Math.abs(it.contribution))));

  const cell = $derived<Cell>(frame.get(country.code) ?? { move: null, z: null });
  const z = $derived(cell.z);
  const move = $derived(cell.move);
  const zAbs = $derived(Math.abs(z ?? 0));
  const zLabel = $derived(zAbs < 1 ? 'Normal day' : zAbs < 2 ? 'Notable' : zAbs < 3 ? 'Large' : 'Extreme');
  const zColor = $derived(z == null || zAbs < 1 ? '#C5CAD4' : z < 0 ? '#FF6B7C' : '#78ABFF');
  const rank = $derived.by(() => {
    const r = rankFromBottom(frame, country.code, mode);
    const v = valueOf(cell, mode);
    if (!r || v == null) return '';
    const place = v < 0 ? r.place : r.of - r.place + 1;
    const what = `${mode === 'z' ? 'most unusual' : 'biggest'} ${v < 0 ? 'fall' : 'rise'}`;
    return `${place === 1 ? what[0].toUpperCase() + what.slice(1) : ordinal(place) + ' ' + what} of ${r.of} markets`;
  });
  const rec = $derived(recovery(country));

  // Reaction chart: the cumulative move as a line (blue above the pre-event close, red below it), with each
  // day's own move as a bar underneath.
  const W = 320, TOP = 8, MID = 104, BAR0 = 114, BARH = 34, H = 150;
  const tr = $derived(country.trace);
  const xi = (i: number) => (tr.length < 2 ? 0 : (i / (tr.length - 1)) * W);
  const idx = (off: number) => tr.findIndex((p) => p.offset === off);
  const lo = $derived(Math.min(-1, ...tr.map((p) => p.cum)));
  const hi = $derived(Math.max(1, ...tr.map((p) => p.cum)));
  const yc = (v: number) => TOP + ((hi - v) / (hi - lo)) * (MID - TOP);
  const line = $derived(tr.length < 2 ? '' : 'M' + tr.map((p, i) => `${xi(i).toFixed(1)},${yc(p.cum).toFixed(1)}`).join('L'));
  const area = $derived(line ? `${line}L${W},${yc(0).toFixed(1)}L0,${yc(0).toFixed(1)}Z` : '');
  const maxZ = $derived(Math.max(3, ...tr.map((p) => Math.abs(p.z ?? 0))));
  const bw = $derived(tr.length ? Math.max(1.5, (W / tr.length) * 0.62) : 2);
  let chart: SVGSVGElement | undefined = $state();
  let hoverI = $state<number | null>(null);
  function hoverAt(e: PointerEvent) {
    const r = chart!.getBoundingClientRect();
    hoverI = Math.max(0, Math.min(tr.length - 1, Math.round(((e.clientX - r.left) / r.width) * (tr.length - 1))));
  }
  const nowI = $derived(idx(offset));
  const shownI = $derived(hoverI ?? (nowI >= 0 ? nowI : null));
  const shown = $derived(shownI == null ? null : tr[shownI]);
  const dayText = (off: number) => (off === 0 ? 'Event day' : off > 0 ? `Day +${off}` : `${-off}d before`);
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
    <div class="who">
      <h2>{country.name}</h2>
      <div class="label"><Tip text={TIPS.etf}>Tracked through {country.etf}</Tip></div>
    </div>
    <div class="mv">
      <div class="move" style:color={toneFor(move)}>{#if move == null}n/a{:else}<Num value={move} format={pct2} />{/if}</div>
      <div class="when" class:live={replaying}>{when}</div>
    </div>
  </div>
  {#if rank}<div class="rank"><i style:background={toneFor(move)}></i>{rank}</div>{/if}

  <div class="box gauge">
    <div class="dial">
      <Arc frac={zAbs / 4} color={zColor} ticks={[0.25, 0.5, 0.75]}>
        <span class="zbig" style:color={zColor}>{#if z == null}n/a{:else}<Num value={zAbs} format={(v) => v.toFixed(1) + 'x'} />{/if}</span>
      </Arc>
    </div>
    <div class="gtext">
      <div class="label"><Tip text={TIPS.howUnusual}>How unusual</Tip></div>
      <div class="zlabel" style:color={zColor}>{z == null ? 'No value yet' : zLabel}</div>
      <div class="small"><Tip text={TIPS.normalSwing}>a normal swing</Tip>{#if country.vol}{' '}for {country.name} is about ±{country.vol.toFixed(1)}% a day (trailing year before the event).{/if}</div>
    </div>
  </div>

  <div>
    <div class="rowb mb"><span class="label"><Tip text={TIPS.reaction}>Reaction over time</Tip></span>
      {#if shown}<span class="read"><b>{dayText(shown.offset)}</b> · {shortDate(shown.date)}</span>{/if}
    </div>
    <div class="spark">
      <svg bind:this={chart} viewBox="0 0 {W} {H}" preserveAspectRatio="none" role="img" aria-label="Move since the close before the event, and each day's size of move relative to normal"
        onpointermove={hoverAt} onpointerdown={hoverAt} onpointerleave={() => (hoverI = null)}>
        <defs>
          <clipPath id="cp-up"><rect x="0" y="0" width={W} height={yc(0)} /></clipPath>
          <clipPath id="cp-dn"><rect x="0" y={yc(0)} width={W} height={H} /></clipPath>
          <linearGradient id="cp-gu" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4C8BFF" stop-opacity="0.45" /><stop offset="1" stop-color="#4C8BFF" stop-opacity="0.03" /></linearGradient>
          <linearGradient id="cp-gd" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#FF4D63" stop-opacity="0.45" /><stop offset="1" stop-color="#FF4D63" stop-opacity="0.03" /></linearGradient>
        </defs>
        {#each WIN_OFFSETS as off}
          {#if idx(off) > 0}<line x1={xi(idx(off))} x2={xi(idx(off))} y1="0" y2={H} class="wl" class:ev={off === 0} />{/if}
        {/each}
        <line x1="0" x2={W} y1={yc(0)} y2={yc(0)} class="base" />
        <line x1="0" x2={W} y1={BAR0 + BARH / 2} y2={BAR0 + BARH / 2} class="base faint" />
        {#key country.code + event.id}
        <g class="in">
          <g clip-path="url(#cp-up)"><path d={area} fill="url(#cp-gu)" /><path d={line} class="cl up" /></g>
          <g clip-path="url(#cp-dn)"><path d={area} fill="url(#cp-gd)" /><path d={line} class="cl dn" /></g>
          {#each tr as p, i}
            {#if p.z != null}
              {@const h = Math.max(0.6, (Math.min(maxZ, Math.abs(p.z)) / maxZ) * (BARH / 2))}
              <rect x={xi(i) - bw / 2} width={bw} y={p.z >= 0 ? BAR0 + BARH / 2 - h : BAR0 + BARH / 2} height={h} rx="0.6" fill={p.z >= 0 ? '#4C8BFF' : '#FF4D63'} opacity={shownI === i ? 1 : 0.6} />
            {/if}
          {/each}
        </g>
        {/key}
        {#if shownI != null && shown}
          <line x1="0" x2="0" y1="0" y2={H} class="cur" class:hov={hoverI != null} style:transform="translateX({xi(shownI)}px)" />
        {/if}
      </svg>
      {#if shownI != null && shown}
        <i class="pin" class:hov={hoverI != null} style:left="{(xi(shownI) / W) * 100}%" style:top="{(yc(shown.cum) / H) * 100}%" style:background={shown.offset < 0 ? '#8A91A0' : shown.cum >= 0 ? '#78ABFF' : '#FF6B7C'}></i>
      {/if}
      <span class="yl t">{pct1(hi)}</span><span class="yl b">{pct1(lo)}</span>
    </div>
    <div class="legend2">
      <span><i class="k line"></i>since the event {#if shown && shown.offset >= 0}<b style:color={toneFor(shown.cum)}>{pct2(shown.cum)}</b>{/if}</span>
      <span><i class="k bars"><i></i><i></i><i></i></i>that day {#if shown?.z != null}<b style:color={toneFor(shown.z)}>{zText(shown.z)}</b>{/if}</span>
    </div>
  </div>

  {#if rec}
    <div class="facts">
      <div class="fact">
        <div class="label"><Tip text={TIPS.recovery}>Lowest close</Tip></div>
        {#if rec.trough.cum < 0}
          <div class="fv" style:color="var(--fell)">{pct1(rec.trough.cum)}</div>
          <div class="fs">{dayText(rec.trough.offset)} · {shortDate(rec.trough.date)}</div>
        {:else}
          <div class="fv" style:color="var(--rose)">None</div>
          <div class="fs">never closed below its pre-event level in the {rec.last + 1} {rec.last ? 'days' : 'day'} shown</div>
        {/if}
      </div>
      <div class="fact">
        <div class="label"><Tip text={TIPS.recovery}>Back above</Tip></div>
        {#if !rec.below}
          <div class="fv na">—</div><div class="fs">it did not close below it</div>
        {:else if rec.back}
          <div class="fv" style:color="var(--rose)">Day +{rec.back.offset}</div>
          <div class="fs">first close at or above the pre-event level · {shortDate(rec.back.date)}</div>
        {:else}
          <div class="fv na">Not yet</div>
          <div class="fs">still below after the {rec.last + 1} trading {rec.last ? 'days' : 'day'} shown</div>
        {/if}
      </div>
    </div>
  {/if}

  <div class="bars">
    {#each event.windows as w, i}
      <div class="bar" class:on={!replaying && i === win}>
        <span class="mono" style:color={toneFor(country.moves[i])}>{metricText(country.z[i], mode, country.moves[i])}</span>
        <span class="small">{w}</span>
      </div>
    {/each}
  </div>

  {#if fx?.status === 'ok'}
    <div class="sec">
      <div class="label mb"><Tip text={TIPS.currency}>{fx.code} against the US dollar</Tip></div>
      <div class="bars">
        {#each event.windows as w, i}
          <div class="bar" class:on={!replaying && i === win}>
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
      <span class="chip" class:ok={expl?.status === 'ok'}>{expl?.status === 'ok' ? expl.label : 'Not available'}</span>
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
          <span class="pn">{it.name} <span class="small">{it.weight.toFixed(1)}% of fund · {pct1(it.move)}</span></span>
          <span class="mono pts" style:color={toneFor(it.contribution)}>{it.contribution >= 0 ? '+' : '-'}{Math.abs(it.contribution).toFixed(2)} pts</span>
          <i class="pbar" style:width="{(Math.abs(it.contribution) / maxPts) * 100}%" style:background={toneFor(it.contribution)}></i>
        </div>
      {/each}
      <p class="small">Fund weight × company move, in percentage points of the fund, at {event.windows[win]}. Companies with price data cover {contrib.covered_weight.toFixed(0)}% of the fund. Holdings as of {contrib.as_of ?? 'an unknown date'}, from {contrib.source}. {contrib.detail}</p>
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
  .panel { flex: 0 1 348px; min-width: 0; background: linear-gradient(180deg, rgba(255, 255, 255, 0.035), rgba(255, 255, 255, 0.012)), var(--panel); border: 1px solid var(--line); border-radius: var(--r); box-shadow: 0 20px 50px rgba(0, 0, 0, 0.35); padding: 18px; display: flex; flex-direction: column; gap: 16px; }
  @media (min-width: 1000px) {
    .panel { overflow-y: auto; min-height: 0; }
    .panel > :global(*) { flex-shrink: 0; }
  }
  .pick { display: flex; flex-direction: column; gap: 6px; }
  select { font: inherit; font-size: 14px; color: var(--text); background-color: rgba(255, 255, 255, 0.04); border: 1px solid var(--line); border-radius: 999px; padding: 9px 14px; min-height: 40px; }
  select:hover { border-color: var(--outline); }
  .top { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; }
  .who { min-width: 0; }
  h2 { margin: 0 0 6px; font-weight: 700; font-size: 30px; letter-spacing: -0.035em; line-height: 1.05; text-wrap: balance; }
  .mv { text-align: right; flex: none; }
  .move { font-family: var(--mono); font-weight: 500; font-size: 26px; letter-spacing: -0.04em; line-height: 1.1; }
  .when { margin-top: 5px; font-family: var(--mono); font-size: 10px; letter-spacing: 0.08em; text-transform: uppercase; color: var(--muted); }
  .when.live { color: var(--rose); }
  .rank { display: flex; align-items: center; gap: 8px; margin-top: -6px; font-size: 13px; color: var(--soft); }
  .rank i { width: 6px; height: 6px; border-radius: 50%; box-shadow: 0 0 8px currentColor; }
  .box { background: var(--page); border: 1px solid var(--line); border-radius: 12px; padding: 12px; }
  .gauge { display: grid; grid-template-columns: 124px minmax(0, 1fr); align-items: center; gap: 14px; }
  .zbig { font-weight: 700; font-size: 27px; letter-spacing: -0.04em; line-height: 1; }
  .zlabel { margin-top: 5px; font-size: 17px; font-weight: 700; letter-spacing: -0.02em; transition: color 0.3s ease; }
  .gtext .small { margin-top: 5px; }
  .rowb { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
  .read { font-family: var(--mono); font-size: 10.5px; color: var(--muted); white-space: nowrap; }
  .read b { color: var(--text); font-weight: 500; }
  .mono { font-family: var(--mono); font-size: 12px; }
  .small { margin: 8px 0 0; font-size: 12px; line-height: 1.5; color: var(--muted); }
  .mb { margin-bottom: 8px; }
  .spark { position: relative; height: 150px; background: var(--page); border: 1px solid var(--line); border-radius: 12px; overflow: hidden; }
  .spark svg { position: absolute; inset: 0; width: 100%; height: 100%; cursor: crosshair; touch-action: pan-y; }
  .base { stroke: rgba(255, 255, 255, 0.22); vector-effect: non-scaling-stroke; }
  .base.faint { stroke: rgba(255, 255, 255, 0.08); }
  .wl { stroke: rgba(255, 255, 255, 0.07); stroke-dasharray: 2 4; vector-effect: non-scaling-stroke; }
  .wl.ev { stroke: rgba(255, 255, 255, 0.3); stroke-dasharray: 3 3; }
  .cl { fill: none; stroke-width: 1.8; stroke-linejoin: round; stroke-linecap: round; vector-effect: non-scaling-stroke; }
  .cl.up { stroke: #78abff; } .cl.dn { stroke: #ff6b7c; }
  .in { animation: chartin 0.5s ease-out both; }
  @keyframes chartin { from { opacity: 0; } }
  .cur { stroke: rgba(255, 255, 255, 0.5); vector-effect: non-scaling-stroke; transition: transform 0.4s linear; pointer-events: none; }
  .cur.hov { transition: none; }
  .pin { position: absolute; width: 9px; height: 9px; margin: -4.5px 0 0 -4.5px; border-radius: 50%; border: 2px solid var(--page); box-shadow: 0 0 10px currentColor; pointer-events: none; transition: left 0.4s linear, top 0.4s linear; }
  .pin.hov { transition: none; }
  .yl { position: absolute; left: 6px; font-family: var(--mono); font-size: 9px; color: var(--muted); pointer-events: none; }
  .yl.t { top: 4px; } .yl.b { top: 92px; }
  .legend2 { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 4px 12px; margin-top: 8px; font-size: 11.5px; color: var(--muted); }
  .legend2 b { font-family: var(--mono); font-weight: 500; margin-left: 4px; }
  .k { display: inline-block; vertical-align: middle; margin-right: 6px; }
  .k.line { width: 14px; height: 2px; border-radius: 1px; background: linear-gradient(90deg, #ff6b7c, #78abff); }
  .k.bars { display: inline-flex; align-items: flex-end; gap: 2px; height: 10px; }
  .k.bars i { width: 3px; border-radius: 1px; background: #78abff; height: 100%; }
  .k.bars i:nth-child(2) { height: 55%; background: #ff6b7c; } .k.bars i:nth-child(3) { height: 80%; }
  .facts { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .fact { padding: 10px 12px; border-radius: 12px; background: var(--page); border: 1px solid var(--line); min-width: 0; }
  .fv { margin-top: 6px; font-size: 20px; font-weight: 700; letter-spacing: -0.03em; }
  .fv.na { color: var(--muted); }
  .fs { margin-top: 3px; font-size: 11.5px; line-height: 1.4; color: var(--muted); }
  .bars { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 6px; }
  .bar { display: flex; flex-direction: column; gap: 3px; padding: 8px 8px 7px; border-radius: 10px; border: 1px solid var(--line); background: rgba(255, 255, 255, 0.02); transition: border-color 0.25s ease, background-color 0.25s ease; }
  .bar.on { border-color: rgba(76, 139, 255, 0.7); background: rgba(76, 139, 255, 0.1); }
  .bar .mono { font-size: 13px; font-weight: 500; }
  .bar .small { margin: 0; font-size: 10.5px; white-space: nowrap; }
  .sec { border-top: 1px solid var(--line); padding-top: 14px; }
  .chip { padding: 2px 10px; border-radius: 999px; border: 1px solid var(--outline); font-family: var(--mono); font-size: 11px; color: var(--soft); }
  .chip.ok { border-color: rgba(120, 171, 255, 0.5); color: var(--rose); background: rgba(76, 139, 255, 0.1); }
  .player { position: relative; display: flex; justify-content: space-between; gap: 8px; padding: 8px 0 10px; font-size: 14px; }
  .pn { min-width: 0; }
  .pn .small { display: block; margin: 1px 0 0; font-size: 11.5px; }
  .pts { white-space: nowrap; flex: none; }
  .pbar { position: absolute; left: 0; bottom: 3px; height: 2px; border-radius: 1px; opacity: 0.8; transition: width 0.5s var(--ease); }
  .src { display: block; padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; margin-bottom: 6px; text-decoration: none; color: var(--text); transition: border-color 0.18s ease, background-color 0.18s ease, transform 0.18s var(--ease); }
  .src:hover { border-color: var(--accent); background: rgba(76, 139, 255, 0.08); transform: translateX(2px); }
  .srct { display: block; font-size: 13px; line-height: 1.4; }
  .src .small { margin: 2px 0 0; display: block; }
  .why { text-wrap: pretty; margin: 0; font-size: 15px; line-height: 1.6; }
  .small a { color: var(--rose); }
  /* Collapsible sections: closed until opened; the chevron turns when open. */
  .fold > summary { list-style: none; cursor: pointer; align-items: center; margin: -4px -6px 0; padding: 4px 6px; border-radius: 8px; transition: background-color 0.18s ease; }
  .fold > summary::-webkit-details-marker { display: none; }
  .fold > summary:hover { background: rgba(255, 255, 255, 0.05); }
  .fold > summary:hover .label { color: var(--text); }
  .fold > summary::after { content: ''; flex: none; width: 6px; height: 6px; margin: 0 4px 0 8px; border-right: 1.5px solid var(--muted); border-bottom: 1.5px solid var(--muted); rotate: -45deg; transition: rotate 0.25s var(--ease); }
  .fold[open] > summary { margin-bottom: 10px; }
  .fold[open] > summary::after { rotate: 45deg; }
  .fold > summary .label { margin-right: auto; }
  .fold > summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .fold[open] > :not(summary) { animation: foldin 0.3s var(--ease) both; }
  @keyframes foldin { from { opacity: 0; transform: translateY(-4px); } }
  @media (max-width: 700px) {
    .panel { padding: 14px; }
    h2 { font-size: 26px; }
    .src { padding: 12px; }
  }
</style>
