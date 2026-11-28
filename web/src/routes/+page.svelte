<script lang="ts">
  import { onMount } from 'svelte';
  import { getCountry, getEvent, listEvents } from '$lib/api';
  import type { CountryDetail, EventDetail, EventSummary } from '$lib/types';
  import type { Mode } from '$lib/format';
  import { prefs } from '$lib/prefs.svelte';
  import { metricText, pct2, toneFor } from '$lib/format';
  import EventList from '$lib/components/EventList.svelte';
  import EventCenter from '$lib/components/EventCenter.svelte';
  import Tip from '$lib/components/Tip.svelte';
  import CountryPanel from '$lib/components/CountryPanel.svelte';

  let events = $state<EventSummary[]>([]);
  let eventId = $state('');
  let detail = $state<EventDetail | null>(null);
  let error = $state('');
  let win = $state(0);
  let mode = $state<Mode>('z');
  let view = $state<'map' | 'tiles'>('map');
  let selected = $state('JP');
  let zoomed = $state(false);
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
  const goTab = (t: Tab) => { tab = t; window.scrollTo({ top: 0 }); };

  const toggleTips = () => prefs.setHelpTips(!prefs.helpTips);

  // "?" toggles the tips, unless the person is typing or using a modifier key.
  function onkey(e: KeyboardEvent) {
    if (e.key !== '?' || e.ctrlKey || e.metaKey || e.altKey) return;
    const t = e.target as HTMLElement | null;
    if (t && (t.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(t.tagName))) return;
    toggleTips();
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
      detail = d;
    } catch (e) {
      error = String(e);
    }
  }

  onMount(async () => {
    prefs.load();
    try {
      events = await listEvents();
      // Optional deep links, e.g. ?event=e1&sel=JP&zoom=1&view=tiles&win=1&mode=raw
      const q = new URLSearchParams(location.search);
      const known = events.find((e) => e.id === q.get('event'));
      if (q.get('sel')) selected = q.get('sel')!.toUpperCase();
      zoomed = q.get('zoom') === '1';
      if (q.get('view') === 'tiles') view = 'tiles';
      if (q.get('mode') === 'raw') mode = 'raw';
      if (q.get('tab') === 'events' || q.get('tab') === 'country') tab = q.get('tab') as Tab;
      win = Math.min(3, Math.max(0, Number(q.get('win') ?? 0) || 0));
      if (events.length) await load((known ?? events[0]).id);
    } catch (e) {
      error = `Could not reach the API. Start it with: .venv/bin/uvicorn backend.api:app --port 8000 (${e})`;
    }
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
      <Tip always focusable={false} text={`Help tips are ${prefs.helpTips ? 'on' : 'off'}. When on, hovering a dotted label explains what it shows and how it is calculated. Click or press ? to turn them ${prefs.helpTips ? 'off' : 'on'}.`}>
        <button class="seg help" aria-label="Help tips" aria-pressed={prefs.helpTips} onclick={toggleTips}>?</button>
      </Tip>
    </div>
  </header>

  {#if error}
    <div class="empty">{error}</div>
  {:else if !detail || !country}
    <div class="label">Loading…</div>
  {:else}
    <div class="cols">
      <div class="pane" class:active={tab === 'events'}>
      <EventList {events} selected={eventId} onpick={(id) => { win = 0; load(id); goTab('map'); }} />
      </div>
      <div class="pane" class:active={tab === 'map'}>
      <EventCenter
        event={detail} {win} {mode} {view} {selected} {zoomed}
        onwin={(i) => (win = i)} onmode={(m) => (mode = m)} onview={(v) => (view = v)}
        onpick={(code, zoom) => { selected = code; zoomed = zoom; }}
        onzoomout={() => (zoomed = false)}
      />
      </div>
      <div class="pane" class:active={tab === 'country'}>
      <CountryPanel event={detail} {country} detail={countryDetail} failed={countryError} {win} {mode} />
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
  header { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; }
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
  .sub { margin-top: 4px; }
  .right { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .pane { display: none; width: 100%; min-width: 0; }
  .pane.active { display: block; }
  .picked, .tabs { display: none; }
  @media (max-width: 999px) {
    .page { padding: 12px 12px calc(124px + env(safe-area-inset-bottom)); padding-left: max(12px, env(safe-area-inset-left)); padding-right: max(12px, env(safe-area-inset-right)); gap: 12px; }
    header { flex-wrap: nowrap; }
    h1 { font-size: 21px; }
    .sub { font-size: 10px; }
    .tag { display: none; }
    .right { flex: none; }
    .seismo { width: 32px; height: 22px; }
    .picked {
      display: flex; align-items: center; gap: 10px; position: fixed; z-index: 20; left: 12px; right: 12px;
      bottom: calc(60px + env(safe-area-inset-bottom)); padding: 10px 14px; min-height: 48px; border-radius: 8px;
      background: #383b42; border: 1px solid var(--accent); box-shadow: 0 6px 18px rgba(0, 0, 0, 0.5);
    }
    .pname { font-weight: 800; font-size: 15px; }
    .pmove { font-family: var(--mono); font-size: 12px; flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .pgo { font-family: var(--mono); font-size: 12px; color: var(--accent); }
    .tabs {
      display: grid; grid-template-columns: repeat(3, 1fr); position: fixed; z-index: 30; left: 0; right: 0; bottom: 0;
      padding-bottom: env(safe-area-inset-bottom); background: #17191c; border-top: 1px solid var(--line);
    }
    .tabs button { min-height: 56px; text-align: center; background: transparent; color: var(--muted); font-family: var(--mono); font-size: 12px; letter-spacing: 0.06em; text-transform: uppercase; border-top: 2px solid transparent; }
    .tabs button[aria-current='page'] { color: var(--text); border-top-color: var(--accent); }
  }
  @media (min-width: 1000px) { .pane { display: contents; } }
  .help { display: flex; align-items: center; justify-content: center; width: 36px; height: 36px; min-height: 0; padding: 0; text-align: center; line-height: 1; font-weight: 800; font-size: 14px; }
  .tag { padding: 6px 12px; border: 1px solid var(--outline); border-radius: 4px; font-family: var(--mono); font-size: 11px; color: var(--soft); }
  .cols { display: flex; flex-wrap: wrap; gap: 12px; align-items: stretch; }
  @media (min-width: 1000px) {
    .page { height: 100vh; overflow: hidden; }
    .cols { flex: 1; min-height: 0; flex-wrap: nowrap; }
  }
</style>
