// Portfolio lens: how a mix of countries would have moved over an event's windows. Pure functions, no
// storage; the mix lives in the page address (`pf=JP:40,US:60`) so a link carries it.
import type { CountryReaction } from './types';

export interface Holding { code: string; weight: number }
export interface Line { code: string; name: string; share: number; move: number | null; points: number | null }
export interface Result {
  /** Weighted % move for the window, over the countries that have a value for it; null if none do. */
  total: number | null;
  lines: Line[];
  /** Countries in the mix with no value for this window (a recent event's later windows). */
  missing: string[];
}

export function parseMix(text: string | null, valid: Set<string>): Holding[] {
  const out: Holding[] = [];
  for (const part of (text ?? '').split(',')) {
    const [code, w] = part.split(':');
    const weight = Number(w);
    const c = (code ?? '').toUpperCase();
    if (valid.has(c) && Number.isFinite(weight) && weight > 0 && !out.some((h) => h.code === c)) out.push({ code: c, weight: Math.min(1000, weight) });
  }
  return out;
}

export const mixText = (mix: Holding[]) => mix.map((h) => `${h.code}:${+h.weight.toFixed(2)}`).join(',');

export function evaluate(mix: Holding[], countries: CountryReaction[], win: number): Result {
  const by = new Map(countries.map((c) => [c.code, c]));
  const rows = mix.map((h) => ({ h, c: by.get(h.code) })).filter((r) => r.c);
  const priced = rows.filter((r) => r.c!.moves[win] != null);
  const sum = priced.reduce((a, r) => a + r.h.weight, 0);
  const lines: Line[] = rows.map(({ h, c }) => {
    const move = c!.moves[win];
    const share = sum > 0 && move != null ? h.weight / sum : 0;
    return { code: h.code, name: c!.name, share, move, points: move == null ? null : share * move };
  });
  return {
    total: sum > 0 ? lines.reduce((a, l) => a + (l.points ?? 0), 0) : null,
    lines,
    missing: rows.filter((r) => r.c!.moves[win] == null).map((r) => r.c!.name)
  };
}
