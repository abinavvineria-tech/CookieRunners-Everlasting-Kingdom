import { createPetalCatch, moveBasket, ORIGINAL_CONCEPTS, petalCatchToSession, stepPetalCatch, type PetalCatchState } from './engine.js';
import type { GameMount, GameMountOptions } from './mount-types.js';

/** Canvas mount for Petal Catch — pointer, touch and ←/→ keys all move the basket. */
export function mountOriginals(el: HTMLElement, opts: GameMountOptions = {}): GameMount {
  const s: PetalCatchState = createPetalCatch(opts.seed ?? Math.floor(Math.random() * 1e9));
  let result: ReturnType<typeof petalCatchToSession> | null = null;
  let raf = 0; let last = performance.now(); let destroyed = false;
  el.innerHTML = '';
  const wrap = document.createElement('div');
  const concepts = document.createElement('p');
  concepts.textContent = ORIGINAL_CONCEPTS.map((c) => `${c.title} — ${c.tagline} [${c.status}]`).join('  ·  ');
  const canvas = document.createElement('canvas');
  canvas.width = s.width; canvas.height = s.height;
  canvas.style.width = '100%'; canvas.style.maxWidth = '640px'; canvas.style.touchAction = 'none';
  canvas.setAttribute('tabindex', '0'); canvas.setAttribute('aria-label', 'Petal Catch game canvas. Use arrow keys to move the basket.');
  const btnLeft = document.createElement('button'); btnLeft.textContent = '◀ Move';
  const btnRight = document.createElement('button'); btnRight.textContent = 'Move ▶';
  const btnRestart = document.createElement('button'); btnRestart.textContent = 'Restart';
  wrap.append(concepts, canvas, btnLeft, btnRight, btnRestart);
  el.append(wrap);
  const ctx = canvas.getContext('2d')!;
  const pointerX = (e: PointerEvent) => {
    const r = canvas.getBoundingClientRect();
    return ((e.clientX - r.left) / r.width) * s.width;
  };
  canvas.addEventListener('pointermove', (e) => moveBasket(s, pointerX(e)));
  canvas.addEventListener('pointerdown', (e) => moveBasket(s, pointerX(e)));
  const keys = new Set<string>();
  const onKey = (e: KeyboardEvent) => { if (e.key.startsWith('Arrow')) { keys.add(e.key); e.preventDefault(); } };
  const offKey = (e: KeyboardEvent) => keys.delete(e.key);
  canvas.addEventListener('keydown', onKey); canvas.addEventListener('keyup', offKey);
  btnLeft.addEventListener('pointerdown', () => keys.add('ArrowLeft'));
  btnLeft.addEventListener('pointerup', () => keys.delete('ArrowLeft'));
  btnRight.addEventListener('pointerdown', () => keys.add('ArrowRight'));
  btnRight.addEventListener('pointerup', () => keys.delete('ArrowRight'));
  btnRestart.addEventListener('click', () => { Object.assign(s, createPetalCatch(opts.seed ?? Math.floor(Math.random() * 1e9))); result = null; });
  function frame(now: number) {
    if (destroyed) return;
    const dt = (now - last) / 1000; last = now;
    if (keys.has('ArrowLeft')) moveBasket(s, s.basketX - 420 * dt);
    if (keys.has('ArrowRight')) moveBasket(s, s.basketX + 420 * dt);
    stepPetalCatch(s, dt);
    ctx.fillStyle = '#0b2a6f'; ctx.fillRect(0, 0, s.width, s.height);
    ctx.fillStyle = '#f2c94c'; ctx.fillRect(0, s.height - 4, s.width, 4);
    for (const p of s.petals) { ctx.fillStyle = p.golden ? '#f2c94c' : '#e0679a'; ctx.beginPath(); ctx.arc(p.x, p.y, p.golden ? 11 : 9, 0, Math.PI * 2); ctx.fill(); }
    ctx.fillStyle = '#ffffff'; ctx.fillRect(s.basketX - s.basketWidth / 2, s.height - 30, s.basketWidth, 18);
    ctx.fillStyle = '#ffffff'; ctx.font = 'bold 17px sans-serif';
    ctx.fillText(`Score ${s.score} · Caught ${s.caught} · Lives ${'❤️'.repeat(Math.max(0, s.lives))} · ${Math.max(0, Math.ceil(s.duration - s.elapsed))}s`, 12, 24);
    if (s.finished && !result) {
      result = petalCatchToSession(s);
      ctx.fillText(`Finished! Score ${s.score} · +${result.xpEarned} XP`, 12, 52);
      opts.onSession?.(result);
    }
    raf = requestAnimationFrame(frame);
  }
  raf = requestAnimationFrame(frame);
  return {
    destroy: () => { destroyed = true; cancelAnimationFrame(raf); el.innerHTML = ''; },
    getResult: () => result,
  };
}
