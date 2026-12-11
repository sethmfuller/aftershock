// What the map, tiles and strip show at one moment, and the facts worked out from the daily traces.
// Pure functions over the API's event detail; nothing here invents a value.
import type { CountryReaction, EventDetail } from './types';
import type { Mode } from './format';

/** Trading-day offsets from the event day at which the four windows end. */
export const WIN_OFFSETS = [0, 1, 5, 21];

export interface Cell { move: number | null; z: number | null }
export type Frame = Map<string, Cell>;

/**
 * Each country's move and unusualness at a window (`day` null: the API's own numbers) or at any trading
 * day after the event (`day` = offset from the event day, from the daily trace). For a day the unusualness
 * is the same formula the windows use: move / (normal daily swing x sqrt(trading days)), with day 0 = 1 day.
 */
export function frameAt(countries: CountryReaction[], win: number, day: number | null): Frame {
  const out: Frame = new Map();
  for (const c of countries) {
    if (day == null) { out.set(c.code, { move: c.moves[win] ?? null, z: c.z[win] ?? null }); continue; }
    const p = c.trace.find((t) => t.offset === day);
    const move = p ? p.cum : null;
    out.set(c.code, { move, z: move == null || !c.vol ? null : move / (c.vol * Math.sqrt(day + 1)) });
  }
  return out;
}

export const valueOf = (cell: Cell | undefined, mode: Mode): number | null => (mode === 'z' ? cell?.z ?? null : cell?.move ?? null);

/** The last trading-day offset any country has a trace point for (0 when there is none after the event). */
export function lastOffset(countries: CountryReaction[]): number {
  let last = 0;
  for (const c of countries) for (const p of c.trace) if (p.offset > last) last = p.offset;
  return last;
}

/** Calendar date of a trading-day offset, from the first country that has it. */
export function dateAt(countries: CountryReaction[], offset: number): string | null {
  for (const c of countries) {
    const p = c.trace.find((t) => t.offset === offset);
    if (p) return p.date;
  }
  return null;
}

export interface Recovery {
  /** The lowest close after the event, against the pre-event close. */
  trough: { offset: number; cum: number; date: string };
  /** First close below the pre-event close; null if it never closed below in the days shown. */
  below: { offset: number; date: string } | null;
  /** First close back at or above the pre-event close after `below`; null if not within the days shown. */
  back: { offset: number; date: string } | null;
  /** Last trading-day offset with data. */
  last: number;
}

/** Lowest point and first close back at or above the pre-event close, within the trace (up to 30 trading days). */
export function recovery(c: CountryReaction): Recovery | null {
  const pts = c.trace.filter((p) => p.offset >= 0);
  if (!pts.length) return null;
  let trough = pts[0];
  for (const p of pts) if (p.cum < trough.cum) trough = p;
  const bi = pts.findIndex((p) => p.cum < 0);
  const below = bi < 0 ? null : pts[bi];
  const back = below ? pts.slice(bi + 1).find((p) => p.cum >= 0) ?? null : null;
  return {
    trough: { offset: trough.offset, cum: trough.cum, date: trough.date },
    below: below && { offset: below.offset, date: below.date },
    back: back && { offset: back.offset, date: back.date },
    last: pts[pts.length - 1].offset
  };
}

export interface RecoverySummary {
  /** Countries that closed below their pre-event close at some point in the days shown. */
  fell: number;
  /** Of those, how many closed back at or above it within the days shown. */
  back: number;
  /** Median trading days from the event day to that close, over the ones that got back. */
  medianDays: number | null;
  /** Days of data after the event day. */
  last: number;
}

export function recoverySummary(countries: CountryReaction[]): RecoverySummary {
  const rs = countries.map(recovery).filter((r): r is Recovery => r != null && r.below != null);
  const days = rs.filter((r) => r.back).map((r) => r.back!.offset).sort((a, b) => a - b);
  const mid = days.length >> 1;
  return {
    fell: rs.length,
    back: days.length,
    medianDays: days.length ? (days.length % 2 ? days[mid] : (days[mid - 1] + days[mid]) / 2) : null,
    last: lastOffset(countries)
  };
}

/** 1-based place of `code` when countries are ordered from the lowest value up (1 = fell the most). */
export function rankFromBottom(frame: Frame, code: string, mode: Mode): { place: number; of: number } | null {
  const mine = valueOf(frame.get(code), mode);
  if (mine == null) return null;
  const vals = [...frame.values()].map((c) => valueOf(c, mode)).filter((v): v is number => v != null);
  return { place: vals.filter((v) => v < mine).length + 1, of: vals.length };
}

// ---- Across every event (the patterns view) ----

export interface PatternRow {
  code: string; name: string;
  /** One value per event, in the order given; null where the event has no value at this window. */
  values: (number | null)[];
  /** Mean absolute value over the events that have one. */
  meanAbs: number | null;
  fell: number; n: number;
}

export function patternRows(details: EventDetail[], win: number, mode: Mode): PatternRow[] {
  const first = details[0];
  if (!first) return [];
  return first.countries.map((c0) => {
    const values = details.map((d) => {
      const c = d.countries.find((x) => x.code === c0.code);
      return c ? (mode === 'z' ? c.z[win] : c.moves[win]) ?? null : null;
    });
    const moves = details.map((d) => d.countries.find((x) => x.code === c0.code)?.moves[win] ?? null).filter((v): v is number => v != null);
    const have = values.filter((v): v is number => v != null);
    return {
      code: c0.code, name: c0.name, values,
      meanAbs: have.length ? have.reduce((a, v) => a + Math.abs(v), 0) / have.length : null,
      fell: moves.filter((m) => m < 0).length, n: moves.length
    };
  });
}

/** Pearson correlation over the positions where both have a value; null with fewer than 5 shared points. */
export function correlation(a: (number | null)[], b: (number | null)[]): number | null {
  const xs: number[] = [], ys: number[] = [];
  for (let i = 0; i < a.length; i++) if (a[i] != null && b[i] != null) { xs.push(a[i]!); ys.push(b[i]!); }
  const n = xs.length;
  if (n < 5) return null;
  const mx = xs.reduce((s, v) => s + v, 0) / n, my = ys.reduce((s, v) => s + v, 0) / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) { sxy += (xs[i] - mx) * (ys[i] - my); sxx += (xs[i] - mx) ** 2; syy += (ys[i] - my) ** 2; }
  return sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : null;
}

/** The countries whose values across events track `code` most closely, best first. */
export function closest(rows: PatternRow[], code: string, top = 3): { code: string; name: string; r: number }[] {
  const me = rows.find((r) => r.code === code);
  if (!me) return [];
  return rows
    .filter((r) => r.code !== code)
    .map((r) => ({ code: r.code, name: r.name, r: correlation(me.values, r.values) }))
    .filter((x): x is { code: string; name: string; r: number } => x.r != null)
    .sort((x, y) => y.r - x.r)
    .slice(0, top);
}
