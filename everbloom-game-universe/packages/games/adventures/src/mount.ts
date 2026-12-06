import { actAdventure, adventureToSession, AREAS, createAdventure, type AdventureState } from './engine.js';
import type { GameMount, GameMountOptions } from './mount-types.js';

export function mountAdventures(el: HTMLElement, opts: GameMountOptions = {}): GameMount {
  const s: AdventureState = createAdventure(opts.seed ?? Math.floor(Math.random() * 1e9));
  const started = Date.now();
  let result: ReturnType<typeof adventureToSession> | null = null;
  el.innerHTML = '';
  const wrap = document.createElement('div');
  wrap.innerHTML = `<div class="eb-bars"></div><div class="eb-actions"><button data-a="attack">⚔️ Attack</button><button data-a="heal">🧪 Potion</button><button data-a="advance">🧭 Advance</button></div><div class="eb-log" aria-live="polite"></div>`;
  el.append(wrap);
  const bars = wrap.querySelector('.eb-bars') as HTMLElement;
  const log = wrap.querySelector('.eb-log') as HTMLElement;
  function render() {
    const area = AREAS[s.areaIndex];
    bars.textContent = `${area?.name} · ❤️ HP ${s.playerHp}/${s.playerMaxHp} · 🧪 ${s.potions} · 🔮 Relics ${s.relics}/2${s.enemy ? ` · ${s.enemy.emoji} ${s.enemy.name} HP ${s.enemy.hp}/${s.enemy.maxHp}` : ''}${s.finished ? (s.won ? ' · 🏆 Quest complete!' : ' · 💀 Fallen') : ''}`;
    log.textContent = s.log.slice(-6).join(' ');
    if (s.finished && !result) {
      result = adventureToSession(s, 'normal', Math.round((Date.now() - started) / 1000));
      opts.onSession?.(result);
    }
  }
  wrap.querySelectorAll('button').forEach((b) => b.addEventListener('click', () => {
    actAdventure(s, (b as HTMLElement).dataset.a as 'attack' | 'heal' | 'advance');
    render();
  }));
  render();
  return { destroy: () => { el.innerHTML = ''; }, getResult: () => result };
}
