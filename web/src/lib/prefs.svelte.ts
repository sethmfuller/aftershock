// Viewer preferences, remembered in this browser only. Storage can be blocked, so every access is guarded.
const KEY = 'aftershock.helpTips';

class Prefs {
  helpTips = $state(true);

  // A saved choice wins. With none, tips start off for people who ask their system for reduced motion.
  load() {
    let saved: string | null = null;
    try {
      saved = localStorage.getItem(KEY);
    } catch { /* storage unavailable: use the default */ }
    if (saved === 'on' || saved === 'off') this.helpTips = saved === 'on';
    else if (typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches) this.helpTips = false;
  }

  setHelpTips(on: boolean) {
    this.helpTips = on;
    try {
      localStorage.setItem(KEY, on ? 'on' : 'off');
    } catch { /* not remembered, still applies for this visit */ }
  }
}

export const prefs = new Prefs();
