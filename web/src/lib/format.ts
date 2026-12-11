import type { TracePoint, WorldPoint } from './types';

export type Mode = 'z' | 'raw';

const UP = ['#2A3140', '#1D3F80', '#2459CC', '#3277F5', '#62A0FF'];
const DN = ['#2A3140', '#74202E', '#AD2A3A', '#E23B4C', '#FF5A6E'];

export const pct1 = (v: number) => (v >= 0 ? '+' : '') + v.toFixed(1) + '%';
export const pct2 = (v: number) => (v >= 0 ? '+' : '') + v.toFixed(2) + '%';
export const zText = (v: number) => (v >= 0 ? '+' : '-') + Math.abs(v).toFixed(1) + 'x';
export const metricText = (v: number | null, mode: Mode, moveForRaw: number | null) =>
  mode === 'z' ? (v == null ? 'n/a' : zText(v)) : moveForRaw == null ? 'n/a' : pct1(moveForRaw);

// Colour steps: the size at which each darker shade starts (x normal swing, or percent).
export const Z_STEPS = [0.3, 1, 2, 3];
export const RAW_STEPS = [0.5, 1.5, 3, 5];
const step = (a: number, t: number[]) => (a < t[0] ? 0 : a < t[1] ? 1 : a < t[2] ? 2 : a < t[3] ? 3 : 4);
const stepZ = (a: number) => step(a, Z_STEPS);
const stepRaw = (a: number) => step(a, RAW_STEPS);
/** Fill for a covered country with no value yet (a recent event's later days). */
export const NO_DATA = '#1B202B';
export const LEGEND = [...DN].reverse().concat(UP.slice(1));

/** Fill colour for a tile or country; `value` is z or % move depending on mode. */
export function fillFor(value: number | null, mode: Mode): string {
  if (value == null) return NO_DATA;
  const s = (mode === 'z' ? stepZ : stepRaw)(Math.abs(value));
  return (value >= 0 ? UP : DN)[s];
}
export const textOn = (value: number | null, mode: Mode) =>
  value == null || (mode === 'z' ? stepZ : stepRaw)(Math.abs(value)) === 0 ? '#C5CAD4' : '#FFFFFF';
export const toneFor = (v: number | null) => (v == null || v >= 0 ? 'var(--rose)' : 'var(--fell)');

export function magColor(level: string | null): string {
  return level === 'Minor' ? '#4A5266' : level === 'Moderate' ? '#93293A' : level === 'Strong' ? '#C4303F'
    : level === 'Major' ? '#EC3D50' : level === 'Great' ? '#FF5A6E' : '#4A5266';
}

export function longDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-US', {
    month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC'
  }).toUpperCase();
}

/** Mirrored envelope of mean |z| per day (real values; the amplitude is the data). */
export function envelopePoints(trace: WorldPoint[], w: number, h: number, maxZ: number): string {
  if (trace.length < 2) return '';
  const x = (i: number) => (i / (trace.length - 1)) * w;
  const amp = (z: number) => Math.min(1, z / maxZ) * (h / 2 - 2);
  const top = trace.map((p, i) => `${x(i).toFixed(1)},${(h / 2 - amp(p.z)).toFixed(1)}`);
  const bottom = trace.map((p, i) => `${x(i).toFixed(1)},${(h / 2 + amp(p.z)).toFixed(1)}`).reverse();
  return [...top, ...bottom].join(' ');
}

/** Signed daily z as a line around the centre baseline. */
export function signedLine(trace: TracePoint[], w: number, h: number, maxZ: number): string {
  if (trace.length < 2) return '';
  return trace.map((p, i) => {
    const y = h / 2 - Math.max(-1, Math.min(1, (p.z ?? 0) / maxZ)) * (h / 2 - 3);
    return `${((i / (trace.length - 1)) * w).toFixed(1)},${y.toFixed(1)}`;
  }).join(' ');
}

/** "Aug 5, 2024" from an ISO date. */
export function shortDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
}
/** "Aug 5 '24" from an ISO date, for tight column heads. */
export function tinyDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }) + " '" + String(y).slice(2);
}
/** 1 -> "1st", 2 -> "2nd". */
export function ordinal(n: number): string {
  const t = n % 100;
  return n + (t >= 11 && t <= 13 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] ?? 'th');
}
