import type { CountryDetail, EventDetail, EventSummary } from './types';

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json();
}

// `npm run build:public` builds with --mode static: read the files written by scripts/export_static.py
// (same shapes as the API) instead of calling the API. Dev and plain `npm run build` use /api.
const staticData = import.meta.env.MODE === 'static';
const base = staticData ? '/data' : '/api';
const file = (path: string) => (staticData ? `${path}.json` : path);

export const listEvents = () => get<EventSummary[]>(file(`${base}/events`));
export const getEvent = (id: string) => get<EventDetail>(file(`${base}/events/${id}`));
export const getCountry = (id: string, code: string) =>
  get<CountryDetail>(staticData ? `${base}/events/${id}/${code.toUpperCase()}.json` : `${base}/events/${id}/countries/${code}`);

// Every event's detail, for the compare view. Each is fetched once and kept; a failed fetch is forgotten so
// a retry asks again.
const detailCache = new Map<string, Promise<EventDetail>>();
export function getEventCached(id: string): Promise<EventDetail> {
  let p = detailCache.get(id);
  if (!p) {
    p = getEvent(id);
    p.catch(() => detailCache.delete(id));
    detailCache.set(id, p);
  }
  return p;
}
