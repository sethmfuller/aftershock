// Google Analytics 4 loads only after the viewer accepts. The choice is remembered in this browser only; storage can be blocked, so every access is guarded.
const KEY = 'aftershock.analytics';
const MEASUREMENT_ID = 'G-TT2HC7KF35';

export type Consent = 'granted' | 'denied' | null;

export function savedConsent(): Consent {
  try {
    const v = localStorage.getItem(KEY);
    return v === 'granted' || v === 'denied' ? v : null;
  } catch {
    return null;
  }
}

export function saveConsent(choice: 'granted' | 'denied') {
  try {
    localStorage.setItem(KEY, choice);
  } catch { /* not remembered: the notice shows again next visit */ }
}

let loaded = false;

// Adds the Google tag. Does nothing a second time.
export function loadAnalytics() {
  if (loaded) return;
  loaded = true;
  const w = window as unknown as { dataLayer: unknown[] };
  w.dataLayer = w.dataLayer || [];
  function gtag(..._args: unknown[]) { w.dataLayer.push(arguments); }
  gtag('js', new Date());
  gtag('config', MEASUREMENT_ID);
  const s = document.createElement('script');
  s.async = true;
  s.src = `https://www.googletagmanager.com/gtag/js?id=${MEASUREMENT_ID}`;
  document.head.appendChild(s);
}
