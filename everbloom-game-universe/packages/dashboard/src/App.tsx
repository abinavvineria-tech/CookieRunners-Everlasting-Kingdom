import { useCallback, useEffect, useRef, useState } from 'react';
import type {
  Achievement, BuildRecord, Character, Difficulty, GameDescriptor, GameId, InventoryItem,
  LeaderboardEntry, PlayerProfile, PlayerSettings, PublishStatus, SaveSlot, SessionResult,
} from '@everbloom/core';
import { api, getToken, setToken } from './lib/api.js';

type Tab = 'launcher' | 'collection' | 'achievements' | 'leaderboard' | 'inventory' | 'saves' | 'settings' | 'builds' | 'players';
const TABS: { id: Tab; label: string }[] = [
  { id: 'launcher', label: '🎮 Launcher' },
  { id: 'collection', label: '✨ Collection' },
  { id: 'achievements', label: '🏆 Achievements' },
  { id: 'leaderboard', label: '📊 Leaderboard' },
  { id: 'inventory', label: '🎒 Inventory' },
  { id: 'saves', label: '💾 Saves' },
  { id: 'settings', label: '⚙️ Settings' },
  { id: 'builds', label: '🔨 Builds & Publishing' },
  { id: 'players', label: '👥 Players' },
];
const DIFFS: Difficulty[] = ['easy', 'normal', 'hard', 'legendary'];

export default function App() {
  const [tab, setTab] = useState<Tab>('launcher');
  const [games, setGames] = useState<GameDescriptor[]>([]);
  const [player, setPlayer] = useState<PlayerProfile | null>(null);
  const [msg, setMsg] = useState('Welcome to the Everbloom Game Universe 🌸 One Kingdom. Every Cookie. One Everlasting Bloom.');
  const [error, setError] = useState('');
  // auth form
  const [handle, setHandle] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [isRegister, setIsRegister] = useState(true);
  // data panels
  const [characters, setCharacters] = useState<(Character & { unlocked: boolean; owned: boolean })[]>([]);
  const [achievements, setAchievements] = useState<Achievement[]>([]);
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [players, setPlayers] = useState<PlayerProfile[]>([]);
  const [builds, setBuilds] = useState<BuildRecord[]>([]);
  const [publishing, setPublishing] = useState<PublishStatus[]>([]);
  const [lbGame, setLbGame] = useState<GameId>('great-run');
  const [lbDiff, setLbDiff] = useState<Difficulty>('normal');
  const [entries, setEntries] = useState<LeaderboardEntry[]>([]);
  const [saves, setSaves] = useState<SaveSlot[]>([]);
  const [saveGame, setSaveGame] = useState<GameId>('great-run');
  // gameplay
  const [playing, setPlaying] = useState<GameId | null>(null);
  const [lastResult, setLastResult] = useState<SessionResult | null>(null);
  const mountRef = useRef<HTMLDivElement>(null);

  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e));
  const ok = (m: string) => { setMsg(m); setError(''); };

  const refreshMe = useCallback(async () => {
    if (!getToken()) { setPlayer(null); return; }
    try { const r = await api.me(); setPlayer(r.player); document.documentElement.dataset.theme = r.player.settings.theme; }
    catch { setToken(null); setPlayer(null); }
  }, []);

  useEffect(() => { void refreshMe(); }, [refreshMe]);
  useEffect(() => {
    api.games().then((r) => setGames(r.games)).catch(fail);
    api.characters().then((r) => setCharacters(r.characters)).catch(() => undefined);
    api.achievements().then((r) => setAchievements(r.achievements)).catch(() => undefined);
    api.players().then((r) => setPlayers(r.players)).catch(() => undefined);
    api.builds().then((r) => setBuilds(r.builds)).catch(() => undefined);
    api.publishing().then((r) => setPublishing(r.publishing)).catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    if (player) {
      api.inventory().then((r) => setInventory(r.inventory)).catch(fail);
      api.achievements().then((r) => setAchievements(r.achievements)).catch(() => undefined);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [player?.id]);
  useEffect(() => { api.leaderboard(lbGame, lbDiff).then((r) => setEntries(r.entries)).catch(fail); }, [lbGame, lbDiff]);
  useEffect(() => { if (player) api.saves(saveGame).then((r) => setSaves(r.saves)).catch(fail); }, [saveGame, player]);

  // ---- game mounting ----
  useEffect(() => {
    if (!playing || !mountRef.current) return;
    let destroyed = false;
    let mount: { destroy: () => void } | undefined;
    const onSession = async (result: SessionResult) => {
      setLastResult(result);
      if (!getToken()) { ok(`Finished locally: score ${result.score} (+${result.xpEarned} XP pending — log in to bank it into shared progression).`); return; }
      try {
        const r = await api.recordSession(result);
        setPlayer(r.player);
        ok(`Session banked! Score ${result.score} · +${result.xpEarned} XP · +${result.petalsEarned} 🌸 petals${r.unlockedAchievements.length ? ` · 🏆 Unlocked: ${r.unlockedAchievements.join(', ')}` : ''}`);
      } catch (e) { fail(e); }
    };
    (async () => {
      const el = mountRef.current; if (!el) return;
      switch (playing) {
        case 'great-run': { const m = await import('@everbloom/great-run'); if (!destroyed) mount = m.mountGreatRun(el, { onSession }); break; }
        case 'everbloom-kingdom': { const m = await import('@everbloom/kingdom'); if (!destroyed) mount = m.mountKingdom(el, { onSession }); break; }
        case 'everbloom-adventures': { const m = await import('@everbloom/adventures'); if (!destroyed) mount = m.mountAdventures(el, { onSession }); break; }
        case 'cru-football': { const m = await import('@everbloom/cru-football'); if (!destroyed) mount = m.mountCruFootball(el, { onSession }); break; }
        case 'everbloom-originals': { const m = await import('@everbloom/originals'); if (!destroyed) mount = m.mountOriginals(el, { onSession }); break; }
      }
    })().catch(fail);
    return () => { destroyed = true; mount?.destroy(); if (mountRef.current) mountRef.current.innerHTML = ''; };
  }, [playing]);

  async function submitAuth(ev: React.FormEvent) {
    ev.preventDefault(); setError('');
    try {
      const r = isRegister
        ? await api.register({ handle, email, password, ...(displayName ? { displayName } : {}) })
        : await api.login({ handle, password });
      setToken(r.token); setPlayer(r.player);
      ok(`Welcome, ${r.player.displayName} (@${r.player.handle})! Shared progression is live across all games.`);
    } catch (e) { fail(e); }
  }
  async function logout() {
    try { await api.logout(); } catch { /* token cleared locally either way */ }
    setToken(null); setPlayer(null); setInventory([]); ok('Logged out. Your blooms are saved on the server.');
  }

  const selGame = games.find((g) => g.id === lbGame);

  return (
    <div className="eb-app">
      <header className="eb-header">
        <div>
          <h1>🌸 Everbloom Game Universe</h1>
          <p className="eb-motto">One Kingdom. Every Cookie. One Everlasting Bloom.</p>
        </div>
        {player ? (
          <div className="eb-player-chip">
            <strong>{player.displayName}</strong> <span>@{player.handle}</span>
            <span>Lv {player.level} · {player.title}</span>
            <span>🌸 {player.petals} · 💎 {player.bloomCrystals}</span>
            <button onClick={() => void logout()}>Log out</button>
          </div>
        ) : (
          <form className="eb-auth" onSubmit={submitAuth}>
            <input aria-label="Handle" placeholder="Handle" value={handle} onChange={(e) => setHandle(e.target.value)} required />
            {isRegister && <input aria-label="Email" placeholder="Email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />}
            {isRegister && <input aria-label="Display name" placeholder="Display name (optional)" value={displayName} onChange={(e) => setDisplayName(e.target.value)} />}
            <input aria-label="Password" placeholder="Password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            <button type="submit">{isRegister ? 'Register' : 'Log in'}</button>
            <button type="button" onClick={() => setIsRegister(!isRegister)}>{isRegister ? 'Have an account? Log in' : 'New here? Register'}</button>
          </form>
        )}
      </header>

      {msg && <p className="eb-msg" role="status">{msg}</p>}
      {error && <p className="eb-error" role="alert">⚠️ {error}</p>}

      <nav className="eb-nav" aria-label="Dashboard sections">
        {TABS.map((t) => <button key={t.id} className={tab === t.id ? 'eb-selected' : ''} onClick={() => setTab(t.id)}>{t.label}</button>)}
      </nav>

      {tab === 'launcher' && (
        <section>
          <h2>🎮 Game Launcher</h2>
          <div className="eb-grid">
            {games.map((g) => (
              <article key={g.id} className="eb-card" style={{ borderTopColor: g.accent }}>
                <h3>{g.shortTitle}</h3><p className="eb-tagline">{g.tagline}</p><p>{g.description}</p>
                <p className="eb-meta">{g.genre} · {g.status} · {g.saveSlots} save slots</p>
                <button className="eb-primary" onClick={() => { setPlaying(g.id); setLastResult(null); }}>{playing === g.id ? '▶ Playing…' : '▶ Play'}</button>
              </article>
            ))}
          </div>
          {playing && (
            <div className="eb-stage">
              <h3>Now playing: {games.find((g) => g.id === playing)?.title}</h3>
              <p className="eb-meta">{playing === 'great-run' ? 'Space/tap = jump · ↓/S = slide under gold arches · jump brambles, grab 🌸 petals.' :
                playing === 'everbloom-kingdom' ? 'Build with buttons, then end each season. Survive 12 seasons; finish happy (≥60) to win.' :
                playing === 'everbloom-adventures' ? 'Attack / potion / advance through 3 areas. Claim 2 relics, then defeat the Dusk Warden.' :
                playing === 'cru-football' ? 'Pick a tactic, play each match. Top the group, win the semi, lift the cup in the final!' :
                'Move the basket (mouse / touch / ← →) and catch falling petals. Golden petals are worth 150!'}</p>
              <div ref={mountRef} className="eb-mount" />
              {lastResult && <p className="eb-msg">Last session: score {lastResult.score} · XP +{lastResult.xpEarned} · 🌸 +{lastResult.petalsEarned}{lastResult.won ? ' · 🏆 Won!' : ''}</p>}
              <button onClick={() => setPlaying(null)}>Close game</button>
            </div>
          )}
        </section>
      )}

      {tab === 'collection' && (
        <section><h2>✨ Character Collection</h2>
          {!player && <p>Log in (or register) to unlock characters with your shared level & 🌸 petals.</p>}
          <div className="eb-grid">{characters.map((c) => (
            <article key={c.id} className="eb-card"><h3>{c.name}</h3><p className="eb-tagline">{c.title} · {c.rarity} · {c.role}</p><p>{c.description}</p>
              <p className="eb-meta">Unlock Lv {c.unlockLevel} · {c.unlockCost} 🌸 · SPD {c.stats.speed} AGI {c.stats.agility} POW {c.stats.power} LUK {c.stats.luck}</p>
              {c.owned ? <span>✅ Owned</span> : <button disabled={!player} onClick={async () => { try { const r = await api.unlockCharacter(c.id); setPlayer(r.player); ok(`${c.name} joined your collection!`); const cs = await api.characters(); setCharacters(cs.characters); } catch (e) { fail(e); } }}>Unlock</button>}
            </article>))}
          </div></section>
      )}

      {tab === 'achievements' && (
        <section><h2>🏆 Achievements & Rewards</h2>
          <div className="eb-grid">{achievements.map((a) => (
            <article key={a.id} className="eb-card"><h3>{a.icon} {a.hidden && !a.unlocked ? '???' : a.name}</h3><p>{a.description}</p>
              <p className="eb-meta">{a.unlocked ? `✅ Unlocked ${a.unlockedAt ?? ''}` : `Progress ${a.progress.current}/${a.progress.target}`}</p>
              <p className="eb-meta">Reward: 🌸 {a.reward.petals} · 💎 {a.reward.bloomCrystals}</p></article>))}
          </div></section>
      )}

      {tab === 'leaderboard' && (
        <section><h2>📊 Leaderboards</h2>
          <label>Game <select value={lbGame} onChange={(e) => setLbGame(e.target.value as GameId)}>{games.map((g) => <option key={g.id} value={g.id}>{g.shortTitle}</option>)}</select></label>{' '}
          <label>Difficulty <select value={lbDiff} onChange={(e) => setLbDiff(e.target.value as Difficulty)}>{DIFFS.map((d) => <option key={d} value={d}>{d}</option>)}</select></label>
          <p className="eb-meta">{selGame?.title} · {lbDiff}</p>
          <ol className="eb-list">{entries.map((e) => <li key={e.id}>#{e.rank} @{e.playerHandle} — {e.score} <span className="eb-meta">{e.detail} · {new Date(e.achievedAt).toLocaleDateString()}</span></li>)}</ol>
          {entries.length === 0 && <p>No scores yet — be the first bloom on this board!</p>}
        </section>
      )}

      {tab === 'inventory' && (
        <section><h2>🎒 Inventory</h2>
          {!player ? <p>Log in to see your shared inventory.</p> : <div className="eb-grid">{inventory.map((i) => (
            <article key={i.id} className="eb-card"><h3>{i.icon} {i.name}</h3><p className="eb-meta">{i.rarity} · ×{i.quantity}{i.equipped ? ' · Equipped' : ''}</p><p>{i.description}</p>
              {i.equippable && <button onClick={async () => { try { const r = await api.equipItem(i.id); setInventory(r.inventory); ok(`${i.name} equipped.`); } catch (e) { fail(e); } }}>Equip</button>}{' '}
              <button onClick={async () => { try { const r = await api.consumeItem(i.id); setInventory(r.inventory); ok(`Used 1 × ${i.name}.`); } catch (e) { fail(e); } }}>Consume 1</button>
            </article>))}</div>}
        </section>
      )}

      {tab === 'saves' && (
        <section><h2>💾 Save / Load</h2>
          {!player ? <p>Log in to use cloud save slots.</p> : <>
            <label>Game <select value={saveGame} onChange={(e) => setSaveGame(e.target.value as GameId)}>{games.map((g) => <option key={g.id} value={g.id}>{g.shortTitle}</option>)}</select></label>{' '}
            <button className="eb-primary" onClick={async () => {
              const state = lastResult ? { lastScore: lastResult.score, won: lastResult.won, stats: lastResult.stats } : { note: 'snapshot before any session' };
              try { await api.save(saveGame, 1, { label: `Snapshot ${new Date().toLocaleString()}`, state, summary: { score: lastResult?.score ?? 0, won: lastResult?.won ?? false }, playtimeSeconds: 0 }); ok('Saved to slot 1.'); const r = await api.saves(saveGame); setSaves(r.saves); } catch (e) { fail(e); }
            }}>Save snapshot to slot 1</button>
            <ul className="eb-list">{saves.map((s) => (
              <li key={s.id}>Slot {s.slot} — {s.label} <span className="eb-meta">score {String(s.summary.score ?? '—')} · {new Date(s.updatedAt).toLocaleString()}</span>{' '}
                <button onClick={async () => { try { const r = await api.loadSave(s.gameId, s.slot); ok(`Loaded slot ${s.slot}: ${JSON.stringify(r.save.state)}`); } catch (e) { fail(e); } }}>Load</button>{' '}
                <button onClick={async () => { try { await api.deleteSave(s.gameId, s.slot); const r = await api.saves(saveGame); setSaves(r.saves); ok('Save deleted.'); } catch (e) { fail(e); } }}>Delete</button></li>))}
            </ul>{saves.length === 0 && <p>No saves yet for this game.</p>}
          </>}
        </section>
      )}

      {tab === 'settings' && (
        <section><h2>⚙️ Settings & Accessibility</h2>
          {!player ? <p>Log in to change settings (they sync to every game).</p> : <SettingsForm player={player} onSaved={(p) => { setPlayer(p); ok('Settings saved.'); }} onError={fail} />}
        </section>
      )}

      {tab === 'builds' && (
        <section><h2>🔨 Build Management & Publishing Status</h2>
          <p className="eb-meta">Publishing actions here only update local tracking records. Nothing is posted publicly from this panel — use the Sekai/Vercel flows in the docs.</p>
          <h3>Builds</h3>
          <ul className="eb-list">{builds.map((b) => <li key={b.id}>{b.gameId} · v{b.version} · {b.target} · <strong>{b.status}</strong> <span className="eb-meta">{b.artifactPath} · {(b.artifactSizeBytes / 1024).toFixed(1)} KB · {new Date(b.createdAt).toLocaleString()}</span></li>)}</ul>
          {builds.length === 0 && <p>No builds recorded yet.</p>}
          <button disabled={!player} className="eb-primary" onClick={async () => { try { const r = await api.createBuild({ gameId: lbGame, version: '1.0.0', target: 'web', status: 'ready', artifactPath: 'packages/dashboard/dist', artifactSizeBytes: 0, commit: 'local', notes: 'Recorded from dashboard' }); setBuilds([r.build, ...builds]); ok('Build recorded.'); } catch (e) { fail(e); } }}>Record web build for {selGame?.shortTitle ?? lbGame}</button>
          {!player && <span className="eb-meta"> (log in to record builds)</span>}
          <h3>Publishing (web · android · sekai)</h3>
          <ul className="eb-list">{publishing.map((p) => (
            <li key={`${p.gameId}-${p.target}`}>{p.gameId} → {p.target}: <strong>{p.state}</strong> v{p.version} {p.url ? <a href={p.url} target="_blank" rel="noreferrer">{p.url}</a> : ''}{' '}
              <select aria-label={`Publish state for ${p.gameId} ${p.target}`} value={p.state} onChange={async (e) => { try { await api.setPublishing(p.gameId, p.target, { state: e.target.value as PublishStatus['state'] }); const r = await api.publishing(); setPublishing(r.publishing); ok(`Publishing status updated (${p.gameId} / ${p.target}).`); } catch (err) { fail(err); } }}>
                {(['draft', 'in-review', 'published', 'rejected', 'unpublished'] as const).map((st) => <option key={st} value={st}>{st}</option>)}
              </select></li>))}
          </ul>
        </section>
      )}

      {tab === 'players' && (
        <section><h2>👥 Players</h2>
          <ul className="eb-list">{players.map((p) => <li key={p.id}><strong>{p.displayName}</strong> @{p.handle} · Lv {p.level} {p.title} · 🌸 {p.petals} · 💎 {p.bloomCrystals}</li>)}</ul>
          {players.length === 0 && <p>No players yet — register the first account above!</p>}
        </section>
      )}

      <footer className="eb-footer">Everbloom Game Studio · Royal Blue / Gold / White · Sekai draft + Vercel deployment details in docs/</footer>
    </div>
  );
}

function SettingsForm({ player, onSaved, onError }: { player: PlayerProfile; onSaved: (p: PlayerProfile) => void; onError: (e: unknown) => void }) {
  const [s, setS] = useState<PlayerSettings>(player.settings);
  const [displayName, setDisplayName] = useState(player.displayName);
  useEffect(() => { setS(player.settings); setDisplayName(player.displayName); }, [player]);
  const set = (patch: Partial<PlayerSettings>) => setS((prev) => ({ ...prev, ...patch }));
  return (
    <form className="eb-settings" onSubmit={async (ev) => {
      ev.preventDefault();
      try {
        await api.updateSettings(s);
        document.documentElement.dataset.theme = s.theme;
        const r = await api.updateProfile({ displayName });
        onSaved(r.player);
      } catch (e) { onError(e); }
    }}>
      <label>Display name <input value={displayName} onChange={(e) => setDisplayName(e.target.value)} /></label>
      <label>Master volume <input type="range" min="0" max="1" step="0.05" value={s.masterVolume} onChange={(e) => set({ masterVolume: Number(e.target.value) })} /> {s.masterVolume.toFixed(2)}</label>
      <label>Music volume <input type="range" min="0" max="1" step="0.05" value={s.musicVolume} onChange={(e) => set({ musicVolume: Number(e.target.value) })} /> {s.musicVolume.toFixed(2)}</label>
      <label>SFX volume <input type="range" min="0" max="1" step="0.05" value={s.sfxVolume} onChange={(e) => set({ sfxVolume: Number(e.target.value) })} /> {s.sfxVolume.toFixed(2)}</label>
      <label><input type="checkbox" checked={s.reducedMotion} onChange={(e) => set({ reducedMotion: e.target.checked })} /> Reduced motion</label>
      <label><input type="checkbox" checked={s.highContrast} onChange={(e) => set({ highContrast: e.target.checked })} /> High contrast</label>
      <label><input type="checkbox" checked={s.screenShake} onChange={(e) => set({ screenShake: e.target.checked })} /> Screen shake</label>
      <label><input type="checkbox" checked={s.showFps} onChange={(e) => set({ showFps: e.target.checked })} /> Show FPS</label>
      <label>Colour-blind mode <select value={s.colorBlindMode} onChange={(e) => set({ colorBlindMode: e.target.value as PlayerSettings['colorBlindMode'] })}>
        <option value="off">Off</option><option value="protanopia">Protanopia</option><option value="deuteranopia">Deuteranopia</option><option value="tritanopia">Tritanopia</option></select></label>
      <label>Theme <select value={s.theme} onChange={(e) => set({ theme: e.target.value as PlayerSettings['theme'] })}>
        <option value="royal">Royal (blue/gold/white)</option><option value="twilight">Twilight</option><option value="daylight">Daylight</option></select></label>
      <button className="eb-primary" type="submit">Save settings</button>
    </form>
  );
}
