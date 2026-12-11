<script lang="ts">
  import type { EventDetail } from '#lib/types.ts';
  import type { Holding } from '#lib/portfolio.ts';
  import { evaluate } from '#lib/portfolio.ts';
  import { pct1, pct2, toneFor } from '#lib/format.ts';

  let { event, win, mix, onmix }: {
    event: EventDetail; win: number; mix: Holding[]; onmix: (m: Holding[]) => void;
  } = $props();

  const sorted = $derived([...event.countries].sort((a, b) => a.name.localeCompare(b.name)));
  const free = $derived(sorted.filter((c) => !mix.some((h) => h.code === c.code)));
  const res = $derived(evaluate(mix, event.countries, win));
  const all = $derived(event.windows.map((_, i) => evaluate(mix, event.countries, i)));
  const total = $derived(mix.reduce((a, h) => a + h.weight, 0));
  const name = (code: string) => event.countries.find((c) => c.code === code)?.name ?? code;

  const setWeight = (code: string, v: string) => {
    const w = Number(v);
    if (Number.isFinite(w) && w > 0) onmix(mix.map((h) => (h.code === code ? { ...h, weight: Math.min(1000, w) } : h)));
  };
  // Ready-made mixes with plain, stated weights (equal shares), so nothing about them is invented.
  const have = (codes: string[]) => codes.filter((c) => event.countries.some((x) => x.code === c));
  const PRESETS = $derived([
    { label: 'G7, equal shares', codes: ['US', 'CA', 'GB', 'FR', 'DE', 'IT', 'JP'] },
    { label: 'Asia, equal shares', codes: ['JP', 'CN', 'KR', 'TW', 'IN', 'ID', 'AU'] },
    { label: `All ${event.countries.length}, equal shares`, codes: event.countries.map((c) => c.code) }
  ]);
  const usePreset = (codes: string[]) => onmix(have(codes).map((code) => ({ code, weight: 10 })));
  const tones = $derived(new Map(res.lines.map((l) => [l.code, l.move])));
  function add(e: Event & { currentTarget: HTMLSelectElement }) {
    const code = e.currentTarget.value;
    e.currentTarget.value = '';
    if (code) onmix([...mix, { code, weight: mix.length ? Math.round(total / mix.length) || 10 : 100 }]);
  }
</script>

<details class="lens" open={mix.length > 0}>
  <summary><span class="ic" aria-hidden="true"></span><span class="label">Your portfolio</span> <span class="hint">how a mix of countries would have fared</span><span class="chev" aria-hidden="true"></span></summary>
  <div class="body">
    {#if mix.length}
      <div class="mixbar" aria-hidden="true">
        {#each mix as h (h.code)}<i style:flex-grow={h.weight} style:background={toneFor(tones.get(h.code) ?? null)} title={name(h.code)}></i>{/each}
      </div>
    {:else}
      <div class="presets">
        <span class="hint">Try one:</span>
        {#each PRESETS as p}<button class="seg" onclick={() => usePreset(p.codes)}>{p.label}</button>{/each}
      </div>
    {/if}
    {#each mix as h (h.code)}
      <div class="row">
        <span class="nm">{name(h.code)}</span>
        <label class="wt"><span class="sr">Weight for {name(h.code)}</span>
          <input type="number" min="1" max="1000" step="1" value={h.weight} onchange={(e) => setWeight(h.code, e.currentTarget.value)} />
        </label>
        <span class="share">{total ? ((h.weight / total) * 100).toFixed(0) : 0}%</span>
        <button class="x" aria-label="Remove {name(h.code)}" onclick={() => onmix(mix.filter((x) => x.code !== h.code))}>×</button>
      </div>
    {/each}
    <label class="add">
      <span class="sr">Add a country</span>
      <select onchange={add} disabled={!free.length}>
        <option value="">{mix.length ? 'Add another country…' : 'Add a country to start…'}</option>
        {#each free as c (c.code)}<option value={c.code}>{c.name}</option>{/each}
      </select>
    </label>

    {#if mix.length}
      <div class="out">
        <div class="wins">
          {#each event.windows as w, i}
            <div class="w" class:on={i === win}>
              <div class="label">{w}</div>
              <div class="big" style:color={toneFor(all[i].total)}>{all[i].total == null ? 'n/a' : pct2(all[i].total!)}</div>
            </div>
          {/each}
        </div>
        {#if res.total != null}
          <ul class="lines" aria-label="Contribution by country at {event.windows[win]}">
            {#each [...res.lines].filter((l) => l.points != null).sort((a, b) => Math.abs(b.points!) - Math.abs(a.points!)) as l (l.code)}
              <li><span>{l.name} <small>{(l.share * 100).toFixed(0)}% · {pct1(l.move!)}</small></span><b style:color={toneFor(l.points)}>{l.points! >= 0 ? '+' : ''}{l.points!.toFixed(2)} pts</b></li>
            {/each}
          </ul>
        {/if}
        {#if res.missing.length}<p class="note">No value yet at {event.windows[win]} for {res.missing.join(', ')}; the result leaves {res.missing.length === 1 ? 'it' : 'them'} out.</p>{/if}
        <button class="clear" onclick={() => onmix([])}>Clear</button>
      </div>
    {/if}
    <p class="note">Each country is its US-listed ETF, priced in dollars, weighted as you set above and rebalanced to those weights on the event day. It shows what history did to a mix like this, not a forecast or advice, and it is not what any real fund held.</p>
  </div>
</details>

<style>
  .lens { background: var(--page); border: 1px solid var(--line); border-radius: var(--r); padding: 14px 16px; transition: border-color 0.2s ease; }
  .lens:hover, .lens[open] { border-color: var(--outline); }
  summary { cursor: pointer; display: flex; flex-wrap: wrap; gap: 4px 10px; align-items: center; list-style: none; }
  summary::-webkit-details-marker { display: none; }
  summary:focus-visible { outline: 2px solid var(--accent); outline-offset: 4px; border-radius: 4px; }
  .ic { width: 18px; height: 18px; border-radius: 50%; background: conic-gradient(var(--rose) 0 38%, var(--fell) 38% 64%, #fff 64% 80%, rgba(255, 255, 255, 0.25) 80%); -webkit-mask: radial-gradient(circle, transparent 4.5px, #000 5px); mask: radial-gradient(circle, transparent 4.5px, #000 5px); }
  .chev { margin-left: auto; width: 7px; height: 7px; border-right: 1.5px solid var(--muted); border-bottom: 1.5px solid var(--muted); rotate: -45deg; transition: rotate 0.25s var(--ease); }
  .lens[open] .chev { rotate: 45deg; }
  .hint { font-size: 12px; color: var(--muted); }
  .body { margin-top: 14px; display: flex; flex-direction: column; gap: 8px; animation: open 0.35s var(--ease) both; }
  @keyframes open { from { opacity: 0; transform: translateY(-6px); } }
  .presets { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .presets .seg { min-height: 30px; padding: 4px 12px; }
  .mixbar { display: flex; gap: 2px; height: 8px; border-radius: 4px; overflow: hidden; margin-bottom: 4px; }
  .mixbar i { flex-basis: 0; min-width: 2px; opacity: 0.85; transition: flex-grow 0.4s var(--ease), background-color 0.3s ease; }
  .row { display: grid; grid-template-columns: 1fr 84px 44px 32px; align-items: center; gap: 8px; font-size: 14px; }
  input, select { background-color: var(--raise); color: var(--text); border: 1px solid var(--outline); border-radius: 8px; padding: 6px 10px; font: inherit; min-height: 34px; width: 100%; box-sizing: border-box; }
  input { font-family: var(--mono); font-size: 13px; }
  .share { font-family: var(--mono); font-size: 12px; color: var(--muted); text-align: right; }
  .x { width: 32px; height: 32px; border-radius: 8px; background: transparent; border: 1px solid var(--line); color: var(--muted); font-size: 18px; line-height: 1; text-align: center; padding: 0; }
  .x:hover { color: var(--fell); border-color: var(--fell); }
  .add select { max-width: 280px; }
  .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; }
  .out { margin-top: 6px; display: flex; flex-direction: column; gap: 10px; }
  .wins { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px; }
  .w { border: 1px solid var(--line); border-radius: var(--r2); padding: 9px 11px; background: rgba(255, 255, 255, 0.02); transition: border-color 0.25s ease, background-color 0.25s ease, box-shadow 0.25s ease; }
  .w.on { border-color: rgba(76, 139, 255, 0.8); background: rgba(76, 139, 255, 0.1); box-shadow: 0 0 18px -4px rgba(76, 139, 255, 0.6); }
  .w .label { font-size: 10px; letter-spacing: 0.06em; }
  .big { margin-top: 4px; font-weight: 600; font-size: 20px; letter-spacing: -0.03em; font-family: var(--mono); }
  .lines { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 5px; font-size: 13px; }
  .lines li { display: flex; justify-content: space-between; gap: 12px; }
  .lines small { color: var(--muted); font-family: var(--mono); font-size: 11px; margin-left: 6px; }
  .lines b { font-family: var(--mono); font-weight: 500; white-space: nowrap; }
  .note { margin: 0; font-size: 12px; line-height: 1.5; color: var(--muted); }
  .clear { align-self: flex-start; background: transparent; border: 1px solid var(--outline); color: var(--muted); border-radius: 999px; padding: 4px 12px; font-size: 12px; }
  .clear:hover { color: var(--text); border-color: var(--soft); }
  @media (max-width: 700px) { .wins { grid-template-columns: repeat(2, minmax(0, 1fr)); } .lens { padding: 12px; } }
</style>
