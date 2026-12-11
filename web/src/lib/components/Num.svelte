<script lang="ts">
  import { Tween, prefersReducedMotion } from 'svelte/motion';
  import { cubicOut } from 'svelte/easing';

  // A number that counts to its new value instead of jumping. `format` turns the in-between value into text.
  let { value, format = (v: number) => String(Math.round(v)), duration = 550 }: { value: number; format?: (v: number) => string; duration?: number } = $props();
  // svelte-ignore state_referenced_locally
  const t = new Tween(value, { duration, easing: cubicOut });
  $effect(() => { t.set(value, prefersReducedMotion.current ? { duration: 0 } : undefined); });
</script>

{format(t.current)}
