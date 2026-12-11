<script lang="ts">
  import { onMount, untrack } from 'svelte';
  import { replaceState } from '$app/navigation';
  import { getCountry, getEventCached, listEvents } from '#lib/api.ts';
  import type { CountryDetail, EventDetail, EventSummary, View } from '#lib/types.ts';
  import type { Mode } from '#lib/format.ts';
  import { parseMix, mixText, type Holding } from '#lib/portfolio.ts';
  import { prefs } from '#lib/prefs.svelte.ts';
  import { metricText, pct2, toneFor } from '#lib/format.ts';
  import { frameAt, lastOffset, WIN_OFFSETS } from '#lib/frame.ts';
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
  let view = $state<View>('map');
  // Compare view: the portfolio mix instead of the selected country (cmp=mix in the address).
  let useMix = $state(false);
  let selected = $state('JP');
  let zoomed = $state(false);
  // Portfolio lens mix; lives in the address (pf=JP:40,US:60), never stored.
  let mix = $state<Holding[]>([]);
  // Replay: a trading day after the event shown instead of one of the four windows (null = a window).
  // Not kept in the address; a new event or a window button ends it.
  let day = $state<number | null>(null);
  let playing = $state(false);
  const STEP_MS = 420;
  const endReplay = () => { playing = false; day = null; };
  function togglePlay() {
    if (!detail) return;
    if (playing) { playing = false; return; }
    if (day == null || day >= lastOffset(detail.countries)) day = 0;
    playing = true;
  }
  $effect(() => {
    if (!playing || !detail) return;
    const last = lastOffset(detail.countries);
    const t = setInterval(() => {
      const next = (untrack(() => day) ?? -1) + 1;
      if (next > last) playing = false;
      else day = next;
    }, STEP_MS);
    return () => clearInterval(t);
  });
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
    const inside = (e.target as HTMLElement).closest('.scroll, .wrap, .track, input, select');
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
    else if (e.key === 'r' && detail && (view === 'map' || view === 'tiles')) togglePlay();
    else if ((e.key === 'j' || e.key === 'k') && events.length) {
      const i = events.findIndex((ev) => ev.id === eventId) + (e.key === 'j' ? 1 : -1);
      if (i >= 0 && i < events.length) { win = 0; load(events[i].id); }
    } else if (/^[1-4]$/.test(e.key) && detail) {
      const i = Number(e.key) - 1;
      if (detail.countries.some((c) => c.moves[i] != null)) { endReplay(); win = i; }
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

  async function load(id: string) {
    eventId = id;
    endReplay();
    try {
      const d = await getEventCached(id);
      if (id !== eventId) return; // a later pick overtook this one
      // An unknown country (e.g. from a deep link) falls back to the first one, so the panel
      // and its per-country request always agree.
      if (!d.countries.some((c) => c.code === selected) && d.countries.length) selected = d.countries[0].code;
      // A recent event may not have data for the chosen window yet.
      if (!d.countries.some((c) => c.moves[win] != null)) win = 0;
      const first = detail === null;
      if (first && pendingMix) mix = parseMix(pendingMix, new Set(d.countries.map((c) => c.code)));
      detail = d;
      warm();
    } catch (e) {
      error = String(e);
    }
  }

  // Once the first event is on screen, fetch the rest quietly so switching events, Compare and Patterns are instant.
  let warmed = false;
  function warm() {
    if (warmed) return;
    warmed = true;
    const go = () => events.forEach((e) => void getEventCached(e.id).catch(() => {}));
    if ('requestIdleCallback' in window) requestIdleCallback(go, { timeout: 3000 }); else setTimeout(go, 1200);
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
      if (['tiles', 'compare', 'patterns'].includes(q.get('view') ?? '')) view = q.get('view') as View;
      useMix = q.get('cmp') === 'mix';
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
    if (view !== 'map') q.set('view', view);
    if (view === 'compare' && useMix && mix.length) q.set('cmp', 'mix');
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
  // What the map, tiles, strip and headline numbers show right now.
  const frame = $derived(frameAt(detail?.countries ?? [], win, day));
  const offset = $derived(day ?? WIN_OFFSETS[win]);
  const when = $derived(day == null ? detail?.windows[win] ?? '' : day === 0 ? 'Event day' : `Day +${day}`);
  const cell = $derived(country ? frame.get(country.code) : undefined);
</script>

<svelte:window onkeydown={onkey} />
<svelte:head><title>Aftershock Earth</title></svelte:head>

<div class="page">
  <header>
    <div class="brand">
      <span class="mark">
        <svg class="seismo" viewBox="0 0 40 28" role="img" aria-label="Seismograph line" width="34" height="24">
          <polyline pathLength="1" points="0,14 8,14 11,3 15,25 19,6 23,19 27,11 31,14 40,14" fill="none" stroke="#fff" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round" />
        </svg>
      </span>
      <div>
        <h1 aria-label="Aftershock Earth"><span class="shake" aria-hidden="true">{#each 'Aftershock' as ch, i}<span style="--i:{i}">{ch}</span>{/each}</span> <span class="earth" aria-hidden="true">Earth</span></h1>
        <div class="label sub">How the world's markets react</div>
      </div>
    </div>
    <div class="right">
      <span class="tag">Daily history · US-listed country ETFs</span>
      <button class="seg share" onclick={share} aria-live="polite">{shared ? 'Link copied' : 'Share'}</button>
      <Tip always focusable={false} text={`Help tips are ${prefs.helpTips ? 'on' : 'off'}. When on, hovering a dotted label explains what it shows and how it is calculated. Click or press ? to turn them ${prefs.helpTips ? 'off' : 'on'}. Keys: j and k step through events, 1 to 4 pick the reaction window, r plays or pauses the replay.`}>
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
    <div class="cols" ontouchstart={swipeStart} ontouchend={swipeEnd}>
      <div class="pane" class:active={tab === 'events'}>
      <EventList {events} selected={eventId} onpick={(id) => { win = 0; load(id); goTab('map'); }} onpeek={(id) => void getEventCached(id).catch(() => {})} />
      </div>
      <div class="pane" class:active={tab === 'map'}>
      <EventCenter
        event={detail} {events} {win} {mode} {view} {selected} {zoomed} {mix} {useMix} {frame} {offset} replaying={day != null} {playing} {when}
        onmix={(m) => (mix = m)}
        onsubject={(v) => { if (v === '__mix') useMix = true; else { useMix = false; selected = v; zoomed = false; } }}
        onevent={(id) => load(id)}
        onopen={(id, code) => { selected = code; zoomed = false; if (id !== eventId) load(id); }}
        onwin={(i) => { endReplay(); win = i; }} onmode={(m) => (mode = m)}
        onview={(v) => { if (v === 'compare' || v === 'patterns') endReplay(); view = v; }}
        onpick={(code, zoom) => { selected = code; zoomed = zoom; }}
        onzoomout={() => (zoomed = false)}
        onday={(d) => { playing = false; day = d; }} onplay={togglePlay} onexit={endReplay}
      />
      </div>
      <div class="pane" class:active={tab === 'country'}>
      <CountryPanel event={detail} {country} onpick={(c) => (selected = c)} detail={countryDetail} failed={countryError} {win} {mode} {frame} {offset} replaying={day != null} {when} />
      </div>
    </div>

    {#if tab === 'map'}
      <button class="picked" onclick={() => goTab('country')}>
        <span class="pname">{country.name}</span>
        <span class="pmove" style:color={toneFor(cell?.move ?? null)}>{cell?.move == null ? 'n/a' : pct2(cell.move)} · {metricText(cell?.z ?? null, 'z', null)}</span>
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
  .page { padding: 18px 20px 20px; box-sizing: border-box; display: flex; flex-direction: column; gap: 16px; min-height: 100vh; min-height: 100dvh; }
  header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; }
  .brand { display: flex; align-items: center; gap: 12px; }
  .mark { display: grid; place-items: center; width: 46px; height: 46px; border-radius: 14px; background: linear-gradient(145deg, #5f9bff, #2f63e0 60%, #1b3fa8); box-shadow: 0 8px 26px rgba(59, 130, 246, 0.5), inset 0 1px 0 rgba(255, 255, 255, 0.4); transition: transform 0.4s var(--ease); }
  .brand:hover .mark { transform: rotate(-4deg) scale(1.05); }
  h1 { margin: 0; font-weight: 800; font-size: 24px; letter-spacing: -0.045em; line-height: 1; text-transform: uppercase; }
  .shake span { display: inline-block; animation: tremor 0.9s ease-out both; animation-delay: calc(0.25s + var(--i) * 0.04s); }
  .earth { font-family: var(--serif); font-style: italic; font-weight: 400; font-size: 28px; letter-spacing: -0.01em; text-transform: none; color: var(--rose); margin-left: 1px; }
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
  @media (prefers-reduced-motion: reduce) { .seismo polyline, .brand:hover .seismo polyline { stroke-dashoffset: 0; } }
  .sub { margin-top: 5px; }
  .right { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .retry { margin-left: 8px; }
  .share { min-height: 36px; padding: 6px 14px; }
  .help { display: flex; align-items: center; justify-content: center; width: 36px; height: 36px; min-height: 0; padding: 0; line-height: 1; font-weight: 700; font-size: 14px; }
  .tag::before { content: ''; display: inline-block; width: 6px; height: 6px; margin-right: 8px; border-radius: 50%; background: var(--rose); box-shadow: 0 0 8px var(--rose); vertical-align: 1px; animation: blink 2.4s ease-in-out infinite; }
  @keyframes blink { 50% { opacity: 0.35; } }
  .tag { padding: 6px 12px; border: 1px solid var(--line); border-radius: 999px; background: rgba(255, 255, 255, 0.03); font-family: var(--mono); font-size: 11px; color: var(--soft); }
  .skeleton { display: grid; gap: 12px; grid-template-columns: 1fr; }
  .sk { background: linear-gradient(100deg, var(--panel) 30%, #1a202c 50%, var(--panel) 70%) 0 0 / 300% 100%; border: 1px solid var(--line); border-radius: var(--r); animation: shimmer 1.6s linear infinite; }
  @keyframes shimmer { from { background-position: 100% 0; } to { background-position: 0 0; } }
  .sk.a { height: 120px; } .sk.b { height: 260px; } .sk.c { height: 160px; }
  @media (min-width: 1000px) { .skeleton { grid-template-columns: 304px 1fr 348px; flex: 1; } .sk.a, .sk.b, .sk.c { height: auto; min-height: 400px; } }
  .pane { display: none; width: 100%; min-width: 0; }
  .pane.active { display: block; animation: panein 0.3s var(--ease); }
  @keyframes panein { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: none; } }
  .picked, .tabs { display: none; }
  @keyframes slideup { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }
  .cols { display: flex; flex-wrap: wrap; gap: 14px; align-items: stretch; }
  @media (max-width: 999px) {
    .page { padding: 12px 12px calc(128px + env(safe-area-inset-bottom)); padding-left: max(12px, env(safe-area-inset-left)); padding-right: max(12px, env(safe-area-inset-right)); gap: 12px; }
    header { flex-wrap: nowrap; }
    .mark { width: 38px; height: 38px; border-radius: 11px; }
    .seismo { width: 28px; height: 20px; }
    h1 { font-size: 19px; white-space: nowrap; }
    .earth { font-size: 22px; }
    @media (max-width: 400px) { h1 { font-size: 16px; } .earth { font-size: 19px; } .brand { gap: 9px; } }
    .sub { font-size: 9px; letter-spacing: 0.08em; white-space: nowrap; }
    .tag { display: none; }
    .right { flex: none; flex-wrap: nowrap; }
    .picked {
      display: flex; align-items: center; gap: 10px; position: fixed; z-index: 20; left: 12px; right: 12px;
      bottom: calc(64px + env(safe-area-inset-bottom)); padding: 10px 16px; min-height: 50px; border-radius: 14px;
      background: rgba(22, 27, 38, 0.9); backdrop-filter: blur(14px); border: 1px solid rgba(76, 139, 255, 0.6); box-shadow: 0 12px 30px rgba(0, 0, 0, 0.6), 0 0 24px -6px rgba(76, 139, 255, 0.6); animation: slideup 0.35s var(--ease);
    }
    .pname { font-weight: 700; font-size: 15px; letter-spacing: -0.02em; }
    .pmove { font-family: var(--mono); font-size: 12px; flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .pgo { font-family: var(--mono); font-size: 12px; color: var(--rose); }
    .tabs {
      display: grid; grid-template-columns: repeat(3, 1fr); position: fixed; z-index: 30; left: 0; right: 0; bottom: 0;
      padding-bottom: env(safe-area-inset-bottom); background: rgba(8, 10, 15, 0.9); backdrop-filter: blur(16px); border-top: 1px solid var(--line);
    }
    .tabs button { position: relative; min-height: 56px; text-align: center; background: transparent; color: var(--muted); font-family: var(--mono); font-size: 11.5px; letter-spacing: 0.1em; text-transform: uppercase; }
    .tabs button::before { content: ''; position: absolute; top: 0; left: 30%; right: 30%; height: 2px; border-radius: 0 0 2px 2px; background: var(--accent); box-shadow: 0 0 12px var(--accent); scale: 0 1; transition: scale 0.3s var(--ease); }
    .tabs button[aria-current='page'] { color: var(--text); background: radial-gradient(ellipse 60% 100% at 50% 0, rgba(76, 139, 255, 0.2), transparent 70%); }
    .tabs button[aria-current='page']::before { scale: 1 1; }
  }
  @media (min-width: 1000px) {
    .pane, .pane.active { display: contents; }
    .page { height: 100vh; overflow: hidden; }
    .cols { flex: 1; min-height: 0; flex-wrap: nowrap; }
  }
</style>
