export type View = 'map' | 'tiles' | 'compare' | 'patterns';
export interface TracePoint { offset: number; date: string; z: number | null; cum: number }
export interface WorldPoint { offset: number; z: number }
export interface EventSummary {
  id: string; date: string; title: string; cat: string;
  magnitude: number | null; level: string | null;
  world_trace: WorldPoint[];
  fell: number; countries: number; largest_fall: { code: string; move: number } | null;
}
export interface CountryReaction {
  code: string; name: string; etf: string; vol: number | null;
  moves: (number | null)[]; z: (number | null)[]; trace: TracePoint[];
}
export interface Source { outlet: string; title: string; url: string; date: string | null; checked: boolean }
export interface Epicentre { place: string; lat: number; lon: number; checked: boolean }
export interface EventDetail {
  sources: Source[];
  epicentre: Epicentre | null;
  id: string; date: string; title: string; cat: string; note: string | null;
  magnitude: number | null; level: string | null;
  windows: string[]; world_trace: WorldPoint[];
  countries: CountryReaction[]; method_note: string;
}
export interface Unavailable { status: 'unavailable' | 'hidden'; detail: string; items?: unknown[] }
export interface Contributor { ticker: string; name: string; weight: number; move: number; contribution: number }
export interface ContributorsOk {
  status: 'ok'; by_window: Contributor[][]; as_of: string | null; source: string;
  covered_weight: number; detail: string;
}
export interface ExplanationOk {
  status: 'ok'; label: string; text: string; model: string; generated_at: string;
  cited_sources: number[]; detail: string;
}
export interface CurrencyOk {
  status: 'ok'; code: string; symbol: string; vol: number | null; moves: (number | null)[]; z: (number | null)[]; detail: string;
}
export interface CurrencyNone { status: 'none' | 'unavailable'; code?: string; detail: string }
export interface CountryDetail extends CountryReaction {
  event: { id: string; date: string; title: string };
  contributors: Unavailable | ContributorsOk; currency?: CurrencyOk | CurrencyNone; explanation: Unavailable | ExplanationOk; method_note: string;
}
