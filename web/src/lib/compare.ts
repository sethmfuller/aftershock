// Compare view maths: one country, or the visitor's portfolio mix, across every event at one window.
import type { EventDetail } from './types';
import type { Mode } from './format';
import { evaluate, type Holding } from './portfolio';

export type Subject = { kind: 'country'; code: string } | { kind: 'mix'; mix: Holding[] };

export interface Row {
  id: string; date: string; title: string; magnitude: number | null;
  /** What the bar and main number show: z or % move per `mode` (a mix only has % moves). */
  value: number | null;
  /** The % move, shown beside a z value. */
  move: number | null;
}

export function rowFor(ev: EventDetail, s: Subject, win: number, mode: Mode): Row {
  const base = { id: ev.id, date: ev.date, title: ev.title, magnitude: ev.magnitude };
  if (s.kind === 'mix') {
    const total = evaluate(s.mix, ev.countries, win).total;
    return { ...base, value: total, move: total };
  }
  const c = ev.countries.find((x) => x.code === s.code);
  const move = c?.moves[win] ?? null;
  return { ...base, value: mode === 'z' ? c?.z[win] ?? null : move, move };
}

export interface Summary { n: number; fell: number; median: number | null; mean: number | null }

export function summarise(rows: Row[]): Summary {
  const v = rows.map((r) => r.value).filter((x): x is number => x != null);
  const moves = rows.map((r) => r.move).filter((x): x is number => x != null);
  const sorted = [...v].sort((a, b) => a - b);
  const mid = sorted.length >> 1;
  return {
    n: v.length,
    // "Fell" is always about the % move, so it reads the same in either measure.
    fell: moves.filter((m) => m < 0).length,
    median: sorted.length ? (sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2) : null,
    mean: v.length ? v.reduce((a, b) => a + b, 0) / v.length : null
  };
}
