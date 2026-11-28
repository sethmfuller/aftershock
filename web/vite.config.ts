import { sveltekit } from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-static';
import { defineConfig } from 'vite';

// The FastAPI server runs separately (see README); /api is proxied to it in dev.
export default defineConfig({
  plugins: [sveltekit({ adapter: adapter({ fallback: 'index.html' }), alias: { $lib: 'src/lib' } })],
  server: { proxy: { '/api': 'http://localhost:8000' } }
});
