import { createTournament, cruToSession, playNextMatch, STAGES, TACTIC_MODS, type Tactic, type TournamentState } from './engine.js';
import type { GameMount, GameMountOptions } from './mount-types.js';

export function mountCruFootball(el: HTMLElement, opts: GameMountOptions = {}): GameMount {
  const s: TournamentState = createTournament(opts.seed ?? Math.floor(Math.random() * 1e9), opts.squadRating ?? 76);
  const started = Date.now();
  let result: ReturnType<typeof cruToSession> | null = null;
  let tactic: Tactic = 'balanced';
  el.innerHTML = '';
  const wrap = document.createElement('div');
  wrap.innerHTML = `<div class="eb-bars"></div><div class="eb-actions"></div><div class="eb-log" aria-live="polite"></div>`;
  el.append(wrap);
  const bars = wrap.querySelector('.eb-bars') as HTMLElement;
  const actions = wrap.querySelector('.eb-actions') as HTMLElement;
  const log = wrap.querySelector('.eb-log') as HTMLElement;
  (Object.keys(TACTIC_MODS) as Tactic[]).forEach((t) => {
    const b = document.createElement('button'); b.textContent = TACTIC_MODS[t].label; b.dataset.tactic = t;
    b.addEventListener('click', () => { tactic = t; render(); });
    actions.append(b);
  });
  const play = document.createElement('button'); play.className = 'eb-primary'; play.textContent = '▶ Play Next Match';
  play.addEventListener('click', () => { playNextMatch(s, tactic); render(); });
  actions.append(play);
  function render() {
    const stage = STAGES[Math.min(s.stageIndex, STAGES.length - 1)];
    const last = s.played[s.played.length - 1];
    bars.textContent = `⚽ CRU (rating ${s.squadRating}) · Tactic: ${TACTIC_MODS[tactic].label} · Points ${s.points} · Next: ${s.finished ? '—' : stage}${s.finished ? (s.champion ? ' · 🏆 CHAMPIONS!' : ' · Tournament over') : ''}`;
    log.textContent = last ? `${last.stage} vs ${last.opponent}: ${last.goalsFor}–${last.goalsAgainst}. ${last.events.join(' ')}` : 'Pick a tactic, then play your first group match. One Run. One Dream. One United.';
    play.disabled = s.finished;
    actions.querySelectorAll('button[data-tactic]').forEach((b) => (b as HTMLElement).classList.toggle('eb-selected', (b as HTMLElement).dataset.tactic === tactic));
    if (s.finished && !result) {
      result = cruToSession(s, 'normal', Math.round((Date.now() - started) / 1000));
      opts.onSession?.(result);
    }
  }
  render();
  return { destroy: () => { el.innerHTML = ''; }, getResult: () => result };
}
