<script lang="ts">
  import { onMount } from 'svelte';
  import { loadAnalytics, saveConsent, savedConsent } from '#lib/analytics.ts';

  let open = $state(false);

  onMount(() => {
    const c = savedConsent();
    if (c === 'granted') loadAnalytics();
    else if (c === null) open = true;
  });

  function choose(choice: 'granted' | 'denied') {
    saveConsent(choice);
    if (choice === 'granted') loadAnalytics();
    open = false;
  }
</script>

{#if open}
  <div class="consent" role="region" aria-label="Cookie notice">
    <p>
      Aftershock Earth uses Google Analytics to count visits. It sets cookies and sends your visit to Google. Nothing loads unless you accept.
    </p>
    <div class="row">
      <button class="seg" onclick={() => choose('denied')}>Decline</button>
      <button class="seg blue" aria-pressed="true" onclick={() => choose('granted')}>Accept</button>
    </div>
  </div>
{/if}

<style>
  .consent { position: fixed; z-index: 50; left: 16px; right: 16px; bottom: 16px; max-width: 520px; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; padding: 14px 16px; background: rgba(18, 22, 31, 0.94); backdrop-filter: blur(14px); border: 1px solid var(--outline); border-radius: var(--r); box-shadow: 0 18px 48px rgba(0, 0, 0, 0.6); animation: up 0.4s var(--ease) both; }
  @keyframes up { from { opacity: 0; transform: translateY(12px); } }
  p { margin: 0; flex: 1 1 260px; font-size: 13px; line-height: 1.5; color: var(--soft); }
  .row { display: flex; gap: 8px; }
</style>
