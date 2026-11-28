import type { CountryDetail, EventDetail, EventSummary } from './types';

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path);
  if (!r.ok) throw new Error(`${path}: ${r.status}`);
  return r.json();
}

export const listEvents = () => get<EventSummary[]>('/api/events');
export const getEvent = (id: string) => get<EventDetail>(`/api/events/${id}`);
export const getCountry = (id: string, code: string) => get<CountryDetail>(`/api/events/${id}/countries/${code}`);
