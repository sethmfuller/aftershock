<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import { replaceState } from '$app/navigation';
  import { getCountry, getEvent, listEvents } from '#lib/api.ts';
  import type { CountryDetail, EventDetail, EventSummary } from '#lib/types.ts';
  import type { Mode } from '#lib/format.ts';
  import { parseMix, mixText, type Holding } from '#lib/portfolio.ts';
  import { prefs } from '#lib/prefs.svelte.ts';
  import { metricText, pct2, toneFor } from '#lib/format.ts';
  import EventList from '#lib/components/EventList.svelte';
  import EventCenter from '#lib/components/EventCenter.svelte';
  import Tip from '#lib/components/Tip.svelte';
  import CountryPanel from '#lib/components/CountryPanel.svelte';

  let events = $state<EventSummary[]>([]);
  let eventId = $state('');
  let detail = $state<EventDetail | null>(null);
  let error = $state('');
  let win = $state(0);
  let mode = $state<Mode>('z');
  let view = $state<'map' | 'tiles'>('map');
  let selected = $state('JP');
  let zoomed = $state(false);
  // Portfolio lens mix; lives in the address (pf=JP:40,US:60), never stored.
  let mix = $state<Holding[]>([]);
  let countryDetail = $state<CountryDetail | null>(null);
  let countryError = $state('');
  // Below 1000px only one pane shows at a time, chosen from the bottom bar.
  type Tab = 'events' | 'map' | 'country';
  let tab = $state<Tab>('map');
  const TABS: { id: Tab; label: string }[] = [
    { id: 'events', label: 'Events' },
    { id: 'map', label: 'Reaction' },
    { id: 'country', label: 'Country' }
  ];
  // Swipe left or right to move between the three panes on a phone. Ignored on desktop, for mostly
  // vertical drags, and for drags that start inside something that scrolls sideways (the map, the tiles).
  let swipe: { x: number; y: number } | null = null;
  const narrow = () => window.matchMedia('(max-width: 999px)').matches;
  function swipeStart(e: TouchEvent) {
    const t = e.touches[0];
    const inside = (e.target as HTMLElement).closest('.scroll, .wrap, input, select');
    swipe = e.touches.length === 1 && narrow() && !inside ? { x: t.clientX, y: t.clientY } : null;
  }
  function swipeEnd(e: TouchEvent) {
    if (!swipe) return;
    const t = e.changedTouches[0];
    const dx = t.clientX - swipe.x, dy = t.clientY - swipe.y;
    swipe = null;
    if (Math.abs(dx) < 70 || Math.abs(dx) < 1.8 * Math.abs(dy)) return;
    const i = TABS.findIndex((x) => x.id === tab) + (dx < 0 ? 1 : -1);
    if (i >= 0 && i < TABS.length) goTab(TABS[i].id);
  }
  const goTab = (t: Tab) => { tab = t; window.scrollTo({ top: 0 }); };

  const toggleTips = () => prefs.setHelpTips(!prefs.helpTips);

  // Keys: "?" toggles the tips, j/k step through events, 1-4 pick the reaction window. All are ignored
  // while typing or with a modifier key (arrow keys are left alone so scrolling still works).
  function onkey(e: KeyboardEvent) {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const t = e.target as HTMLElement | null;
    if (t && (t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName))) return;
    if (e.key === '?') toggleTips();
    else if ((e.key === 'j' || e.key === 'k') && events.length) {
      const i = events.findIndex((ev) => ev.id === eventId) + (e.key === 'j' ? 1 : -1);
      if (i >= 0 && i < events.length) { win = 0; load(events[i].id); }
    } else if (/^[1-4]$/.test(e.key) && detail) {
      const i = Number(e.key) - 1;
      if (detail.countries.some((c) => c.moves[i] != null)) win = i;
    }
  }

  let shared = $state(false);
  async function share() {
    const data = { title: `Aftershock Earth: ${detail?.title ?? 'how markets react'}`, url: location.href };
    try {
      if (navigator.share) await navigator.share(data);
      else { await navigator.clipboard.writeText(location.href); shared = true; setTimeout(() => (shared = false), 1800); }
    } catch { /* cancelled or blocked: nothing to do */ }
  }

  // Magnitude-scaled quake: when the user picks another event, the three panes ripple through an SVG
  // displacement filter for about 0.7 s. The push is (magnitude / 10)^3 * 18 px, so a 7.3 moves text a
  // few pixels and a 5 barely at all. Skipped for the first load, for reduced motion and without a magnitude.
  let colsEl: HTMLElement | undefined = $state();
  let quakeMap: SVGFEDisplacementMapElement | undefined = $state();
  let quakeNoise: SVGFETurbulenceElement | undefined = $state();
  let quaking = 0;
  function quake(magnitude: number | null) {
    if (magnitude == null || !colsEl || !quakeMap || !quakeNoise) return;
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const amp = Math.min(12, (magnitude / 10) ** 3 * 18);
    if (amp < 1) return;
    const cols = colsEl, map = quakeMap, noise = quakeNoise;
    const id = ++quaking;
    const start = performance.now();
    cols.style.filter = 'url(#quake)';
    const frame = (now: number) => {
      const t = (now - start) / 700;
      if (id !== quaking) return;
      if (t >= 1) { cols.style.filter = ''; return; }
      map.setAttribute('scale', String(amp * (1 - t) ** 2));
      noise.setAttribute('seed', String(Math.floor(t * 14)));
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  }

  async function load(id: string) {
    eventId = id;
    try {
      const d = await getEvent(id);
      // An unknown country (e.g. from a deep link) falls back to the first one, so the panel
      // and its per-country request always agree.
      if (!d.countries.some((c) => c.code === selected) && d.countries.length) selected = d.countries[0].code;
      // A recent event may not have data for the chosen window yet.
      if (!d.countries.some((c) => c.moves[win] != null)) win = 0;
      const first = detail === null;
      if (first && pendingMix) mix = parseMix(pendingMix, new Set(d.countries.map((c) => c.code)));
      detail = d;
      if (!first) quake(d.magnitude);
    } catch (e) {
      error = String(e);
    }
  }

  let pendingMix: string | null = null;
  async function init() {
    error = '';
    try {
      events = await listEvents();
      // Optional deep links, e.g. ?event=e1&sel=JP&zoom=1&view=tiles&win=1&mode=raw&tab=country
      const q = new URLSearchParams(location.search);
      const known = events.find((e) => e.id === q.get('event'));
      if (q.get('sel')) selected = q.get('sel')!.toUpperCase();
      zoomed = q.get('zoom') === '1';
      if (q.get('view') === 'tiles') view = 'tiles';
      if (q.get('mode') === 'raw') mode = 'raw';
      if (q.get('tab') === 'events' || q.get('tab') === 'country') tab = q.get('tab') as Tab;
      pendingMix = q.get('pf');
      win = Math.min(3, Math.max(0, Number(q.get('win') ?? 0) || 0));
      if (events.length) await load((known ?? events[0]).id);
    } catch (e) {
      error = `Could not load the data (${e}).`;
    }
  }

  onMount(() => {
    prefs.load();
    init();
  });

  // Keep the address in step with what is on screen, so a link can be shared and a reload keeps the view.
  $effect(() => {
    if (!detail) return;
    const q = new URLSearchParams({ event: eventId, sel: selected });
    if (win) q.set('win', String(win));
    if (view === 'tiles') q.set('view', 'tiles');
    if (mode === 'raw') q.set('mode', 'raw');
    if (zoomed && view === 'map') q.set('zoom', '1');
    if (tab !== 'map') q.set('tab', tab);
    if (mix.length) q.set('pf', mixText(mix));
    const url = '?' + q.toString();
    // untrack: the router reads its own state inside replaceState, which must not re-run this effect.
    untrack(() => { try { replaceState(url, {}); } catch { /* router not ready yet */ } });
  });

  // Fetch the per-country extras (contributors) whenever the event or country changes.
  $effect(() => {
    const id = eventId, code = selected;
    if (!id || !detail) return;
    countryDetail = null;
    countryError = '';
    getCountry(id, code)
      .then((d) => { if (id === eventId && code === selected) countryDetail = d; })
      .catch((e) => { if (id === eventId && code === selected) countryError = `Could not load this country's details (${e}).`; });
  });

  const country = $derived(detail?.countries.find((c) => c.code === selected) ?? detail?.countries[0]);
</script>

<svelte:window onkeydown={onkey} />
<svelte:head><title>Aftershock Earth</title></svelte:head>

<div class="page">
  <svg class="defs" width="0" height="0" aria-hidden="true" focusable="false">
    <filter id="quake" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
      <feTurbulence bind:this={quakeNoise} type="fractalNoise" baseFrequency="0.011 0.02" numOctaves="2" seed="1" result="n" />
      <feDisplacementMap bind:this={quakeMap} in="SourceGraphic" in2="n" scale="0" xChannelSelector="R" yChannelSelector="G" />
    </filter>
  </svg>
  <header>
    <div class="brand">
      <svg class="seismo" viewBox="0 0 40 28" role="img" aria-label="Seismograph line" width="40" height="28">
        <polyline pathLength="1" points="0,14 8,14 11,3 15,25 19,6 23,19 27,11 31,14 40,14" fill="none" stroke="#3B82F6" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round" />
      </svg>
      <div>
        <h1 aria-label="Aftershock Earth"><span class="shake" aria-hidden="true">{#each 'Aftershock' as ch, i}<span style="--i:{i}">{ch}</span>{/each}</span> <span class="earth" aria-hidden="true">Earth</span></h1>
        <div class="label sub">How the world's markets react</div>
      </div>
    </div>
    <div class="right">
      <span class="tag">Daily history · US-listed country ETFs</span>
      <button class="seg share" onclick={share} aria-live="polite">{shared ? 'Link copied' : 'Share'}</button>
      <Tip always focusable={false} text={`Help tips are ${prefs.helpTips ? 'on' : 'off'}. When on, hovering a dotted label explains what it shows and how it is calculated. Click or press ? to turn them ${prefs.helpTips ? 'off' : 'on'}. Keys: j and k step through events, 1 to 4 pick the reaction window.`}>
        <button class="seg help" aria-label="Help tips" aria-pressed={prefs.helpTips} onclick={toggleTips}>?</button>
      </Tip>
    </div>
  </header>

  {#if error}
    <div class="empty" role="alert">{error} <button class="seg retry" onclick={init}>Try again</button></div>
  {:else if !detail || !country}
    <div class="skeleton" aria-busy="true" aria-label="Loading">
      <div class="sk a"></div><div class="sk b"></div><div class="sk c"></div>
    </div>
  {:else}
    <!-- svelte-ignore a11y_no_static_element_interactions -->
    <div class="cols" bind:this={colsEl} ontouchstart={swipeStart} ontouchend={swipeEnd}>
      <div class="pane" class:active={tab === 'events'}>
      <EventList {events} selected={eventId} onpick={(id) => { win = 0; load(id); goTab('map'); }} />
      </div>
      <div class="pane" class:active={tab === 'map'}>
      <EventCenter
        event={detail} {win} {mode} {view} {selected} {zoomed} {mix} onmix={(m) => (mix = m)}
        onwin={(i) => (win = i)} onmode={(m) => (mode = m)} onview={(v) => (view = v)}
        onpick={(code, zoom) => { selected = code; zoomed = zoom; }}
        onzoomout={() => (zoomed = false)}
      />
      </div>
      <div class="pane" class:active={tab === 'country'}>
      <CountryPanel event={detail} {country} onpick={(c) => (selected = c)} detail={countryDetail} failed={countryError} {win} {mode} />
      </div>
    </div>

    {#if tab === 'map'}
      <button class="picked" onclick={() => goTab('country')}>
        <span class="pname">{country.name}</span>
        <span class="pmove" style:color={toneFor(country.moves[win])}>{country.moves[win] == null ? 'n/a' : pct2(country.moves[win]!)} · {metricText(country.z[win], 'z', null)}</span>
        <span class="pgo">Details ›</span>
      </button>
    {/if}
    <nav class="tabs" aria-label="Sections">
      {#each TABS as t}
        <button aria-current={tab === t.id ? 'page' : undefined} onclick={() => goTab(t.id)}>{t.label}</button>
      {/each}
    </nav>
  {/if}
</div>

<style>
  .page { padding: 20px; box-sizing: border-box; display: flex; flex-direction: column; gap: 16px; min-height: 100vh; min-height: 100dvh; }
  header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; padding-bottom: 14px; border-bottom: 1px solid var(--line); }
  .seismo { filter: drop-shadow(0 0 6px rgba(59, 130, 246, 0.55)); }
  .brand { display: flex; align-items: center; gap: 12px; }
  h1 { margin: 0; font-weight: 800; font-size: 26px; letter-spacing: -0.03em; line-height: 1; text-transform: uppercase; }
  .shake span { display: inline-block; animation: tremor 0.9s ease-out both; animation-delay: calc(0.25s + var(--i) * 0.04s); }
  .earth { color: #3B82F6; font-weight: 500; letter-spacing: -0.02em; }
  .seismo polyline { stroke-dasharray: 1; stroke-dashoffset: 1; animation: trace 1.1s ease-out 0.1s forwards; }
  .brand:hover .seismo polyline { animation: trace 0.8s ease-out forwards; }
  .brand:hover .shake span { animation: tremor 0.7s ease-out both; animation-delay: calc(var(--i) * 0.03s); }
  @keyframes trace { from { stroke-dashoffset: 1; } to { stroke-dashoffset: 0; } }
  @keyframes tremor {
    0% { transform: translateY(0); }
    15% { transform: translateY(-5px) rotate(-3deg); }
    35% { transform: translateY(4px) rotate(2deg); }
    55% { transform: translateY(-2px); }
    75% { transform: translateY(1px); }
    100% { transform: translateY(0); }
  }
  @media (prefers-reduced-motion: reduce) {
    .shake span, .brand:hover .shake span { animation: none; }
    .seismo polyline, .brand:hover .seismo polyline { animation: none; stroke-dashoffset: 0; }
  }
  .defs { position: absolute; pointer-events: none; }
  .sub { margin-top: 4px; }
  .right { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .retry { margin-left: 8px; }
  .share { min-height: 36px; padding: 6px 12px; text-align: center; }
  .skeleton { display: grid; gap: 12px; grid-template-columns: 1fr; }
  .sk { background: linear-gradient(100deg, var(--panel) 30%, #33363c 50%, var(--panel) 70%) 0 0 / 300% 100%; border: 1px solid var(--line); border-radius: 6px; animation: shimmer 1.6s linear infinite; }
  @keyframes shimmer { from { background-position: 100% 0; } to { background-position: 0 0; } }
  .sk.a { height: 120px; } .sk.b { height: 260px; } .sk.c { height: 160px; }
  @keyframes pulse { 50% { opacity: 0.5; } }
  @media (prefers-reduced-motion: reduce) { .sk { animation: none; } }
  @media (min-width: 1000px) { .skeleton { grid-template-columns: 270px 1fr 310px; flex: 1; } .sk.a, .sk.b, .sk.c { height: auto; min-height: 400px; } }
  .pane { display: none; width: 100%; min-width: 0; }
  .pane.active { display: block; animation: panein 0.22s ease-out; }
  @keyframes panein { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }
  @media (prefers-reduced-motion: reduce) { .pane.active { animation: none; } }
  .picked, .tabs { display: none; }
  @keyframes slideup { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  @media (prefers-reduced-motion: reduce) { .picked { animation: none !important; } }
  @media (max-width: 999px) {
    .page { padding: 12px 12px calc(124px + env(safe-area-inset-bottom)); padding-left: max(12px, env(safe-area-inset-left)); padding-right: max(12px, env(safe-area-inset-right)); gap: 12px; }
    header { flex-wrap: nowrap; }
    h1 { font-size: 21px; white-space: nowrap; }
    @media (max-width: 400px) { h1 { font-size: 17px; } }
    .sub { font-size: 10px; }
    .tag { display: none; }
    .right { flex: none; }
    .seismo { width: 32px; height: 22px; }
    .picked {
      display: flex; align-items: center; gap: 10px; position: fixed; z-index: 20; left: 12px; right: 12px;
      bottom: calc(60px + env(safe-area-inset-bottom)); padding: 10px 14px; min-height: 48px; border-radius: 8px;
      background: rgba(56, 59, 66, 0.92); backdrop-filter: blur(8px); border: 1px solid var(--accent); box-shadow: 0 6px 18px rgba(0, 0, 0, 0.5); animation: slideup 0.3s ease-out;
    }
    .pname { font-weight: 800; font-size: 15px; }
    .pmove { font-family: var(--mono); font-size: 12px; flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .pgo { font-family: var(--mono); font-size: 12px; color: var(--accent); }
    .tabs {
      display: grid; grid-template-columns: repeat(3, 1fr); position: fixed; z-index: 30; left: 0; right: 0; bottom: 0;
      padding-bottom: env(safe-area-inset-bottom); background: rgba(23, 25, 28, 0.94); backdrop-filter: blur(10px); border-top: 1px solid var(--line);
    }
    .tabs button { min-height: 56px; text-align: center; background: transparent; color: var(--muted); font-family: var(--mono); font-size: 12px; letter-spacing: 0.06em; text-transform: uppercase; border-top: 2px solid transparent; }
    .tabs button[aria-current='page'] { color: var(--text); border-top-color: var(--accent); background: linear-gradient(180deg, rgba(59, 130, 246, 0.14), transparent); }
  }
  @media (min-width: 1000px) { .pane, .pane.active { display: contents; } }
  .help { display: flex; align-items: center; justify-content: center; width: 36px; height: 36px; min-height: 0; padding: 0; text-align: center; line-height: 1; font-weight: 800; font-size: 14px; }
  .tag::before { content: ''; display: inline-block; width: 6px; height: 6px; margin-right: 8px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 6px var(--accent); vertical-align: 1px; }
  .tag { padding: 6px 12px; border: 1px solid var(--outline); border-radius: 999px; background: rgba(255, 255, 255, 0.03); font-family: var(--mono); font-size: 11px; color: var(--soft); }
  .cols { display: flex; flex-wrap: wrap; gap: 12px; align-items: stretch; }
  @media (min-width: 1000px) {
    .page { height: 100vh; overflow: hidden; }
    .cols { flex: 1; min-height: 0; flex-wrap: nowrap; }
  }
</style>
