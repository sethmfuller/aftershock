import { sveltekit } from '@sveltejs/kit/vite';
import adapter from '@sveltejs/adapter-static';
import { defineConfig } from 'vite';

// Imports use package.json subpath imports (#lib/...). The FastAPI server runs separately (see README); /api is proxied to it in dev.
export default defineConfig({
  plugins: [sveltekit({ adapter: adapter({ fallback: 'index.html' }) })],
  server: { proxy: { '/api': 'http://localhost:8000' } }
});
