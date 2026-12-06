import Phaser from 'phaser';
import { createRun, stepRun, runToSession, type RunState } from './engine.js';
import type { SessionResult } from '@everbloom/core';

/** Shared mount contract used by every Everbloom game package. */
export interface GameMountOptions {
  onSession?: (result: SessionResult) => void;
  seed?: number;
  speedMultiplier?: number;
}
export interface GameMount { destroy: () => void; getResult: () => SessionResult | null; }

/**
 * Phaser 3 renderer for The Great Run.
 * All gameplay maths lives in engine.ts; Phaser only draws state and forwards input,
 * which keeps the rules testable without a browser.
 */
export function mountGreatRun(el: HTMLElement, opts: GameMountOptions = {}): GameMount {
  const state: RunState = createRun(opts.seed ?? Math.floor(Math.random() * 1e9), opts.speedMultiplier ?? 1);
  const input = { jump: false, slide: false };
  let finished: SessionResult | null = null;

  const W = 860; const H = 300; const GROUND = 250;
  const scene = new (class extends Phaser.Scene {
    private gfx!: Phaser.GameObjects.Graphics;
    private hud!: Phaser.GameObjects.Text;
    private msg!: Phaser.GameObjects.Text;
    constructor() { super('great-run'); }
    create() {
      this.gfx = this.add.graphics();
      this.hud = this.add.text(14, 10, '', { fontSize: '18px', color: '#ffffff', backgroundColor: '#0b2a6f', padding: { x: 8, y: 4 } });
      this.msg = this.add.text(W / 2, 90, 'Space / tap = jump   ·   ↓ / S = slide under arches', { fontSize: '16px', color: '#f2c94c' }).setOrigin(0.5);
      this.input.keyboard?.on('keydown-SPACE', () => { input.jump = true; });
      this.input.keyboard?.on('keyup-SPACE', () => { input.jump = false; });
      this.input.keyboard?.on('keydown-DOWN', () => { input.slide = true; });
      this.input.keyboard?.on('keydown-S', () => { input.slide = true; });
      this.input.keyboard?.on('keyup-DOWN', () => { input.slide = false; });
      this.input.keyboard?.on('keyup-S', () => { input.slide = false; });
      this.input.on('pointerdown', () => { input.jump = true; });
      this.input.on('pointerup', () => { input.jump = false; });
    }
    override update(_t: number, deltaMs: number) {
      if (state.alive) stepRun(state, input, deltaMs / 1000);
      else if (!finished) {
        finished = runToSession(state);
        this.msg.setText(`Run over! Score ${finished.score} · Petals ${state.petals} · +${finished.xpEarned} XP — press Restart below to run again`);
        opts.onSession?.(finished);
      }
      const g = this.gfx; g.clear();
      g.fillStyle(0x0b2a6f, 1); g.fillRect(0, 0, W, H);
      g.fillStyle(0x2f6df6, 0.35); g.fillRect(0, GROUND, W, H - GROUND);
      g.fillStyle(0xf2c94c, 1); g.fillRect(0, GROUND, W, 4);
      // Petals
      for (const p of state.petalsList) {
        const sx = 120 + p.x; const sy = GROUND - p.y;
        g.fillStyle(0xe0679a, 1); g.fillCircle(sx, sy, 9);
      }
      for (const o of state.obstacles) {
        const sx = 120 + o.x;
        if (o.kind === 'bramble') { g.fillStyle(0x12a05c, 1); g.fillRect(sx - 12, GROUND - 38, 24, 38); g.fillTriangle(sx - 12, GROUND - 38, sx + 12, GROUND - 38, sx, GROUND - 58); }
        else { g.fillStyle(0xc9a227, 1); g.fillRect(sx - 26, GROUND - 92, 52, 14); g.fillRect(sx - 26, GROUND - 92, 8, 92); g.fillRect(sx + 18, GROUND - 92, 8, 92); }
      }
      // Player (slides = flattened)
      const h = state.sliding ? 22 : 44;
      const py = GROUND - state.playerY - h;
      g.fillStyle(0xffffff, 1); g.fillRoundedRect(104, py, 32, h, 8);
      g.fillStyle(0xe0679a, 1); g.fillCircle(120, py + 10, 6);
      this.hud.setText(`Score ${state.score}   🌸 ${state.petals}   ${Math.floor(state.distance)}m`);
    }
  })();

  const game = new Phaser.Game({
    type: Phaser.AUTO, parent: el, width: W, height: H, backgroundColor: '#0b2a6f',
    scene, scale: { mode: Phaser.Scale.FIT, autoCenter: Phaser.Scale.CENTER_BOTH },
  });
  return {
    destroy: () => { game.destroy(true); },
    getResult: () => finished,
  };
}
