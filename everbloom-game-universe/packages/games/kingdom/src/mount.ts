import { ACTION_COSTS, applyAction, createKingdom, kingdomToSession, MAX_SEASONS, type KingdomAction, type KingdomState } from './engine.js';
import type { GameMount, GameMountOptions } from './mount-types.js';

export function mountKingdom(el: HTMLElement, opts: GameMountOptions & { seed?: number } = {}): GameMount {
  const s: KingdomState = createKingdom(opts.seed ?? Math.floor(Math.random() * 1e9));
  const started = Date.now();
  let result = null as ReturnType<typeof kingdomToSession> | null;
  el.innerHTML = '';
  const wrap = document.createElement('div');
  wrap.innerHTML = `<div class="eb-bars"></div><div class="eb-actions"></div><div class="eb-log" aria-live="polite"></div><button class="eb-primary">End Season 🍃</button>`;
  el.append(wrap);
  const bars = wrap.querySelector('.eb-bars') as HTMLElement;
  const actions = wrap.querySelector('.eb-actions') as HTMLElement;
  const log = wrap.querySelector('.eb-log') as HTMLElement;
  const endBtn = wrap.querySelector('button') as HTMLButtonElement;
  const keys = Object.keys(ACTION_COSTS).filter((k) => k !== 'rest') as KingdomAction[];
  for (const k of keys) {
    const b = document.createElement('button'); b.textContent = ACTION_COSTS[k].label; b.dataset.action = k;
    b.addEventListener('click', () => { applyAction(s, k); finish(); render(); });
    actions.append(b);
  }
  endBtn.addEventListener('click', () => { applyAction(s, 'rest'); finish(); render(); });
  function finish() {
    if (s.finished && !result) {
      result = kingdomToSession(s, 'normal', Math.round((Date.now() - started) / 1000));
      opts.onSession?.(result);
    }
  }
  function render() {
    bars.textContent = `Season ${Math.min(s.season, MAX_SEASONS)}/${MAX_SEASONS} · 💰 Treasury ${Math.round(s.treasury)} · 🌾 Food ${Math.round(s.food)} · 😊 Happiness ${Math.round(s.happiness)} · 👥 Pop ${s.population} · 🌸${s.buildings.garden} 🛖${s.buildings.market} 🏰${s.buildings.hall} 📚${s.buildings.library}${s.finished ? ' · ✅ Reign complete — score recorded!' : ''}`;
    log.textContent = s.log.slice(-6).join(' ');
    for (const b of Array.from(actions.querySelectorAll('button'))) {
      const c = ACTION_COSTS[(b as HTMLElement).dataset.action as KingdomAction];
      (b as HTMLButtonElement).disabled = s.finished || s.treasury < c.treasury || s.food < c.food;
    }
    endBtn.disabled = s.finished;
  }
  render();
  return { destroy: () => { el.innerHTML = ''; }, getResult: () => result };
}
export { MAX_SEASONS };
