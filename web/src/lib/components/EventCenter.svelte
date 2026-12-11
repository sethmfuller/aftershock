<script lang="ts">
  import { untrack } from 'svelte';
  import { fly } from 'svelte/transition';
  import type { EventDetail, EventSummary, View } from '#lib/types.ts';
  import { longDate, magColor, metricText, shortDate, toneFor, LEGEND, Z_STEPS, RAW_STEPS, type Mode } from '#lib/format.ts';
  import { TIPS } from '#lib/tips.ts';
  import { dateAt, lastOffset, recoverySummary, valueOf, type Frame } from '#lib/frame.ts';
  import Tip from './Tip.svelte';
  import Num from './Num.svelte';
  import Arc from './Arc.svelte';
  import WorldMap from './WorldMap.svelte';
  import TileGrid from './TileGrid.svelte';
  import CompareView from './CompareView.svelte';
  import PatternsView from './PatternsView.svelte';
  import Scrubber from './Scrubber.svelte';
  import Spread from './Spread.svelte';
  import Paths from './Paths.svelte';
  import PortfolioLens from './PortfolioLens.svelte';
  import type { Holding } from '#lib/portfolio.ts';

  let { event, events, win, mode, view, selected, zoomed, mix, useMix, frame, offset, replaying, playing, when,
    onmix, onwin, onmode, onview, onpick, onzoomout, onsubject, onevent, onopen, onday, onplay, onexit }: {
    event: EventDetail; events: EventSummary[]; win: number; mode: Mode; view: View; useMix: boolean; selected: string; zoomed: boolean; mix: Holding[];
    /** What is on show now: the values per country, its trading-day offset, whether it is a replay day, and its label. */
    frame: Frame; offset: number; replaying: boolean; playing: boolean; when: string;
    onmix: (m: Holding[]) => void; onsubject: (v: string) => void; onevent: (id: string) => void; onopen: (id: string, code: string) => void;
    onwin: (i: number) => void; onmode: (m: Mode) => void; onview: (v: View) => void;
    onpick: (code: string, zoom: boolean) => void; onzoomout: () => void;
    onday: (offset: number) => void; onplay: () => void; onexit: () => void;
  } = $props();

  // A new event starts at the top of the pane, not wherever the last one was scrolled to.
  let pane: HTMLElement | undefined = $state();
  // (Not in the compare and patterns views, where picking a row would otherwise throw you back up from the list.)
  $effect(() => { event.id; if (!['compare', 'patterns'].includes(untrack(() => view))) pane?.scrollTo({ top: 0 }); });
  const steps = $derived((mode === 'z' ? Z_STEPS : RAW_STEPS).map((v) => (mode === 'z' ? v + 'x' : v + '%')).join(', '));
  const cs = $derived(event.countries);
  const n = $derived(cs.length);
  // Counts use only countries that have a value; a recent event may not have enough trading days yet
  // for the later windows, and missing must not read as "did not fall".
  const withValue = (i: number) => cs.filter((c) => c.moves[i] != null);
  const ready = $derived(event.windows.map((_, i) => withValue(i).length > 0));
  const cells = $derived(cs.map((c) => ({ c, cell: frame.get(c.code) })).filter((x) => x.cell?.move != null));
  const nNow = $derived(cells.length);
  const fell = $derived(cells.filter((x) => x.cell!.move! < 0).length);
  const nMonth = $derived(withValue(3).length);
  const upAfterMonth = $derived(withValue(3).filter((c) => c.moves[3]! >= 0).length);
  const top = $derived([...cells].sort((a, b) => Math.abs(valueOf(b.cell, mode) ?? 0) - Math.abs(valueOf(a.cell, mode) ?? 0))[0]);
  const rec = $derived(recoverySummary(cs));
  const last = $derived(lastOffset(cs));
  const date = $derived(dateAt(cs, offset));
  const stamp = $derived(when + (date ? ' · ' + shortDate(date) : ''));
  const live = $derived(view === 'map' || view === 'tiles');
  const VIEWS: { id: View; label: string }[] = [
    { id: 'map', label: 'World map' }, { id: 'tiles', label: 'Tiles' }, { id: 'compare', label: 'Compare' }, { id: 'patterns', label: 'Patterns' }
  ];
</script>

<section class="panel" bind:this={pane}>
  {#key event.id}
  <header class="hero" in:fly={{ y: 14, duration: 500 }}>
    <div class="htext">
      <div class="eyebrow">
        <span class="label">{longDate(event.date)}</span>
        <span class="cat">{event.cat}</span>
        <span class="badge" style:background={magColor(event.level)}>MAG {event.magnitude == null ? 'n/a' : event.magnitude.toFixed(1)}{#if event.level}{' · ' + event.level.toUpperCase()}{/if}</span>
      </div>
      <h2>{event.title}</h2>
      {#if event.note}<p class="note">{event.note}</p>{/if}
    </div>
    <div class="dial">
      <Tip text={TIPS.magnitude} block>
        <Arc frac={(event.magnitude ?? 0) / 10} color={magColor(event.level)} ticks={[0.2, 0.4, 0.6, 0.8]}>
          <span class="magn">{#if event.magnitude == null}n/a{:else}<Num value={event.magnitude} format={(v) => v.toFixed(1)} duration={900} />{/if}</span>
          <span class="magl">{event.level ?? 'Magnitude'}</span>
        </Arc>
        <span class="label dl">Magnitude</span>
      </Tip>
    </div>
  </header>
  {/key}

  <div class="controls m1">
    <div class="cg">
      <span class="label"><Tip text={TIPS.windows}>Show reaction at</Tip></span>
      <div class="group">
        {#each event.windows as w, i}
          <button class="seg blue" aria-pressed={!replaying && i === win} disabled={!ready[i]} title={ready[i] ? undefined : 'Not enough trading days since the event yet'} onclick={() => onwin(i)}>{w}</button>
        {/each}
      </div>
    </div>
    <div class="cg">
      <span class="label">View</span>
      <div class="group">
        {#each VIEWS as v}
          <button class="seg" aria-pressed={view === v.id} onclick={() => onview(v.id)}>{v.label}</button>
        {/each}
      </div>
    </div>
    <div class="cg">
      <span class="label">Measure</span>
      <div class="group">
        <Tip text={TIPS.vsNormal} focusable={false}><button class="seg" aria-pressed={mode === 'z'} onclick={() => onmode('z')}>Vs normal</button></Tip>
        <Tip text={TIPS.rawMove} focusable={false}><button class="seg" aria-pressed={mode === 'raw'} onclick={() => onmode('raw')}>% move</button></Tip>
      </div>
    </div>
  </div>

  <div class="viz m2">
  {#if view === 'map'}
    <WorldMap eventId={event.id} countries={cs} {frame} label={stamp + (nNow ? ` · ${fell} of ${nNow} fell` : '')} {mode} {selected} {zoomed} {onpick} {onzoomout} />
  {:else if view === 'compare'}
    <CompareView {events} current={event.id} {selected} {win} windowLabel={event.windows[win]} {mode} {mix} {useMix} {onsubject} {onevent} />
  {:else if view === 'patterns'}
    <PatternsView {events} current={event.id} {selected} {win} windowLabel={event.windows[win]} {mode} {onopen} />
  {:else}
    <TileGrid countries={cs} {frame} {mode} {selected} onpick={(c) => onpick(c, false)} />
  {/if}
  </div>

  {#if view !== 'compare'}
  <div class="legend mono m3">
    <span class="lf">Fell</span>
    <span class="ramp">{#each LEGEND as c}<i style:background={c}></i>{/each}</span>
    <span class="lr">Rose</span>
    <span class="legnote">{mode === 'z' ? 'Colour shows how unusual the move is for each country.' : 'Colour shows the raw percent move.'} Shades step up at {steps}, in either direction; gray is smaller.</span>
  </div>
  {/if}

  {#if live}
    <div class="m5">
      <Scrubber eventId={event.id} trace={event.world_trace} windows={event.windows} {offset} {replaying} {playing} {last} {n} dateOf={(o) => dateAt(cs, o)} {onday} {onplay} {onexit} />
    </div>
    <div class="m5"><Spread countries={cs} {frame} {mode} {selected} onpick={(c) => onpick(c, false)} /></div>
  {/if}
  <div class="kpis m4">
    <div class="kpi">
      <div class="label"><Tip text={TIPS.fell}>Fell at this point</Tip></div>
      {#if nNow}
        <div class="big" style:color="var(--fell)"><Num value={fell} /> <small>of {nNow}</small></div>
        <div class="meter" aria-hidden="true"><i style:width="{(fell / nNow) * 100}%"></i></div>
      {:else}
        <div class="big na">n/a <small>not enough trading days yet</small></div>
      {/if}
    </div>
    <div class="kpi">
      <div class="label"><Tip text={TIPS.mostUnusual}>{mode === 'z' ? 'Most unusual move' : 'Biggest move'}</Tip></div>
      {#if top}
        <div class="big nowrap">
          {top.c.code}
          <span class="mono" style:color={toneFor(top.cell!.move)}>{metricText(top.cell!.z, mode, top.cell!.move)}</span>
        </div>
        <div class="sub">{top.c.name}</div>
      {:else}
        <div class="big na">n/a</div>
      {/if}
    </div>
    <div class="kpi">
      <div class="label"><Tip text={TIPS.upAfterMonth}>Up after one month</Tip></div>
      {#if nMonth}
        <div class="big" style:color="var(--rose)"><Num value={upAfterMonth} /> <small>of {nMonth}</small></div>
        <div class="meter up" aria-hidden="true"><i style:width="{(upAfterMonth / nMonth) * 100}%"></i></div>
      {:else}
        <div class="big na">n/a <small>not enough trading days yet</small></div>
      {/if}
    </div>
    <div class="kpi">
      <div class="label"><Tip text={TIPS.backAbove}>Typical recovery</Tip></div>
      {#if rec.medianDays != null}
        <div class="big"><Num value={rec.medianDays} format={(v) => (Number.isInteger(rec.medianDays) ? String(Math.round(v)) : v.toFixed(1))} /> <small>{rec.medianDays === 1 ? 'day' : 'days'}</small></div>
        <div class="sub">{rec.back} of {rec.fell} that fell are back</div>
      {:else if rec.fell}
        <div class="big na">Not yet</div>
        <div class="sub">0 of {rec.fell} that fell are back</div>
      {:else}
        <div class="big na">n/a <small>none closed below</small></div>
      {/if}
    </div>
  </div>

  <div class="m6"><Paths eventId={event.id} countries={cs} {selected} {offset} {last} onpick={(c) => onpick(c, false)} /></div>
  <div class="m6"><PortfolioLens {event} {win} {mix} {onmix} /></div>
  <div class="method">{event.method_note}</div>
</section>

<style>
  .panel { flex: 999 1 480px; min-width: 0; background: linear-gradient(180deg, rgba(255, 255, 255, 0.035), rgba(255, 255, 255, 0.012)), var(--panel); border: 1px solid var(--line); border-radius: var(--r); box-shadow: 0 20px 50px rgba(0, 0, 0, 0.35); padding: 24px; display: flex; flex-direction: column; gap: 16px; container-type: inline-size; }
  @media (min-width: 1000px) {
    .panel { overflow-y: auto; min-height: 0; }
    .panel > :global(*) { flex-shrink: 0; }
  }
  .hero { display: flex; justify-content: space-between; align-items: flex-start; gap: 24px; }
  .htext { min-width: 0; }
  .eyebrow { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 10px; }
  .cat { padding: 2px 9px; border: 1px solid var(--outline); border-radius: 999px; font-family: var(--mono); font-size: 10px; letter-spacing: 0.06em; text-transform: uppercase; color: var(--soft); }
  .badge { display: none; padding: 3px 9px; border-radius: 999px; font-family: var(--mono); font-size: 10.5px; letter-spacing: 0.06em; color: #fff; }
  h2 { text-wrap: balance; margin: 12px 0 0; font-family: var(--serif); font-weight: 400; font-size: clamp(38px, 4.1vw, 60px); line-height: 1; letter-spacing: -0.012em; background: linear-gradient(180deg, #fff 30%, #b9c3d6); -webkit-background-clip: text; background-clip: text; color: transparent; padding-bottom: 0.08em; }
  .note { margin: 14px 0 0; font-size: 15px; line-height: 1.6; color: var(--soft); max-width: 620px; text-wrap: pretty; }
  .dial { flex: none; width: 138px; text-align: center; }
  .dial :global(.tip) { text-decoration: none; }
  .magn { font-size: 34px; font-weight: 700; letter-spacing: -0.05em; line-height: 1; }
  .magl { margin-top: 3px; font-family: var(--mono); font-size: 10px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--soft); }
  .dl { display: block; margin-top: -6px; font-size: 9.5px; }
  .kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
  .kpi { position: relative; overflow: hidden; background: var(--page); border: 1px solid var(--line); border-radius: 14px; padding: 12px 13px 11px; transition: border-color 0.2s ease, transform 0.25s var(--ease), box-shadow 0.25s ease; }
  .kpi:hover { border-color: var(--outline); transform: translateY(-2px); box-shadow: 0 10px 24px rgba(0, 0, 0, 0.35); }
  .kpi .label { font-size: 9.5px; letter-spacing: 0.06em; white-space: nowrap; }
  .big { margin-top: 7px; font-weight: 700; font-size: 27px; letter-spacing: -0.04em; line-height: 1.1; }
  .big small { font-size: 12.5px; font-weight: 500; color: var(--muted); letter-spacing: 0; }
  .nowrap { white-space: nowrap; }
  .big.na { color: var(--muted); }
  .big .mono { font-family: var(--mono); font-size: 15px; font-weight: 500; letter-spacing: -0.02em; margin-left: 2px; }
  .sub { margin-top: 5px; font-size: 11.5px; line-height: 1.35; color: var(--muted); }
  .meter { margin-top: 10px; height: 4px; border-radius: 2px; background: rgba(255, 255, 255, 0.07); overflow: hidden; }
  .meter i { display: block; height: 100%; border-radius: 2px; background: linear-gradient(90deg, #b3303c, #ff6b7c); box-shadow: 0 0 10px rgba(255, 77, 99, 0.6); transition: width 0.6s var(--ease); }
  .meter.up i { background: linear-gradient(90deg, #2459cc, #78abff); box-shadow: 0 0 10px rgba(76, 139, 255, 0.6); }
  .controls { display: flex; flex-wrap: wrap; gap: 12px 18px; align-items: flex-end; justify-content: space-between; margin-top: 6px; }
  .cg { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
  /* Too narrow for all three groups on one line: the windows take the first line to themselves. */
  @container (max-width: 840px) { .cg:first-child { flex-basis: 100%; align-items: flex-start; } }
  .group :global(.tip) { display: inline-flex; text-decoration: none; }
  .legend { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-top: -4px; font-family: var(--mono); font-size: 11px; color: var(--muted); }
  .lf { color: var(--fell); } .lr { color: var(--rose); }
  .ramp { display: inline-flex; border-radius: 4px; overflow: hidden; }
  .legend i { width: 18px; height: 10px; display: inline-block; }
  .legnote { margin-left: 6px; line-height: 1.5; font-family: var(--sans); flex: 1 1 300px; }
  .method { font-size: 12px; line-height: 1.5; color: var(--muted); padding-top: 4px; }
  @media (max-width: 1250px) and (min-width: 1000px) { .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @media (max-width: 700px) {
    .panel { padding: 16px 14px; gap: 12px; }
    .dial { display: none; }
    .badge { display: inline-block; }
    h2 { font-size: 38px; margin-top: 10px; }
    .note { font-size: 14px; }
    .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
    .big { font-size: 26px; }
    .controls { margin-top: 0; }
    .cg { flex: 1 1 100%; }
    .cg > .label { display: none; }
    .controls { gap: 8px; }
    .group { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; }
    .group :global(.tip) { display: block; }
    .group :global(.seg) { width: 100%; padding-left: 2px; padding-right: 2px; }
    @media (max-width: 400px) { .group :global(.seg) { font-size: 11px; } }
    .legend { margin-top: 0; }
    .legnote { margin: 2px 0 0; flex-basis: 100%; }
  }
</style>
