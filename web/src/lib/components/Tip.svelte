<script lang="ts">
  import type { Snippet } from 'svelte';
  import { prefs } from '#lib/prefs.svelte.ts';

  // Hover / keyboard-focus / tap tip. Fixed positioning so it is never clipped by a scrolling pane.
  // focusable=false when the child is already focusable (a button): the tip then follows its focus.
  let { text, children, block = false, focusable = true, always = false }: { text: string; children: Snippet; block?: boolean; focusable?: boolean; always?: boolean } = $props();
  let host: HTMLElement | undefined = $state();
  let open = $state(false);
  let x = $state(0);
  let y = $state(0);
  let below = $state(true);
  const W = 260;

  // always: for the tips toggle itself, which must explain itself even when tips are off.
  const active = $derived(always || prefs.helpTips);

  function show() {
    if (!host || !active) return;
    const r = host.getBoundingClientRect();
    x = Math.max(8, Math.min(r.left, window.innerWidth - W - 8));
    below = r.bottom + 120 < window.innerHeight;
    y = below ? r.bottom + 6 : r.top - 6;
    open = true;
  }
  const hide = () => (open = false);
</script>

<svelte:window onscroll={hide} />

<!-- svelte-ignore a11y_no_noninteractive_tabindex, a11y_no_noninteractive_element_interactions -->
<span
  class="tip"
  class:block
  class:off={!active}
  bind:this={host}
  role="note"
  tabindex={focusable && active ? 0 : undefined}
  onmouseenter={show}
  onmouseleave={hide}
  onfocusin={show}
  onfocusout={hide}
  onkeydown={(e) => e.key === 'Escape' && hide()}
>
  {@render children()}
</span>
{#if open && active}
  <span class="pop" role="tooltip" style:left="{x}px" style:top="{y}px" style:width="{W}px" style:translate={below ? 'none' : '0 -100%'}>{text}</span>
{/if}

<style>
  .tip { display: inline-block; cursor: help; text-decoration: underline dotted rgba(255, 255, 255, 0.22); text-underline-offset: 3px; }
  .tip:not(.off) { transition: text-decoration-color 0.18s ease; }
  .tip:not(.off):hover { text-decoration-color: var(--soft); }
  .tip.off { cursor: inherit; text-decoration: none; }
  .tip.block { display: block; }
  .tip:focus-visible { outline: 1px solid var(--accent); outline-offset: 2px; border-radius: 2px; }
  .pop {
    position: fixed; z-index: 60; box-sizing: border-box; padding: 10px 12px; border-radius: 10px;
    background: rgba(18, 22, 31, 0.96); backdrop-filter: blur(10px); border: 1px solid var(--outline); color: var(--text);
    font: 400 12px/1.55 var(--sans); letter-spacing: 0; text-transform: none; pointer-events: none; white-space: normal; text-align: left;
    box-shadow: 0 12px 32px rgba(0, 0, 0, 0.55); animation: fadein 0.16s ease-out;
  }
  @keyframes fadein { from { opacity: 0; transform: translateY(3px); } to { opacity: 1; } }
</style>
