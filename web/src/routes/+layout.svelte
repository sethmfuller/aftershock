<script lang="ts">
  import '../app.css';
  import ConsentNotice from '#lib/components/ConsentNotice.svelte';
  let { children } = $props();
</script>

{@render children()}
<ConsentNotice />
