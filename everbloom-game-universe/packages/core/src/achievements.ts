import type { Achievement, GameId, PlayerProfile } from './types.js';

/**
 * Achievement definitions and evaluation.
 *
 * An achievement is satisfied by a pure predicate over the player profile,
 * which keeps evaluation deterministic and trivially testable.
 */

export interface AchievementDefinition {
  id: string;
  name: string;
  description: string;
  hidden: boolean;
  games: GameId[];
  icon: string;
  reward: Achievement['reward'];
  /** Returns progress toward the unlock condition. */
  progress: (player: PlayerProfile) => { current: number; target: number };
}

function totalPlays(player: PlayerProfile): number {
  return Object.values(player.stats).reduce((sum, stats) => sum + stats.plays, 0);
}

function gamePlays(player: PlayerProfile, gameId: GameId): number {
  return player.stats[gameId]?.plays ?? 0;
}

function bestScore(player: PlayerProfile, gameId: GameId): number {
  return player.stats[gameId]?.bestScore ?? 0;
}

export const ACHIEVEMENT_DEFINITIONS: readonly AchievementDefinition[] = [
  {
    id: 'first-steps',
    name: 'First Steps',
    description: 'Complete your first run in any game.',
    hidden: false,
    games: ['great-run', 'everbloom-kingdom', 'everbloom-adventures', 'cru-football'],
    icon: '🌱',
    reward: { petals: 50, bloomCrystals: 0, items: [] },
    progress: (player) => ({ current: Math.min(1, totalPlays(player)), target: 1 }),
  },
  {
    id: 'dedicated-bloom',
    name: 'Dedicated Bloom',
    description: 'Play 25 sessions across the universe.',
    hidden: false,
    games: ['great-run', 'everbloom-kingdom', 'everbloom-adventures', 'cru-football', 'everbloom-originals'],
    icon: '🌸',
    reward: { petals: 150, bloomCrystals: 1, items: [] },
    progress: (player) => ({ current: totalPlays(player), target: 25 }),
  },
  {
    id: 'great-distance',
    name: 'Against the Dusk',
    description: 'Reach 2,000 points in The Great Run.',
    hidden: false,
    games: ['great-run'],
    icon: '🏃',
    reward: { petals: 100, bloomCrystals: 0, items: [] },
    progress: (player) => ({ current: bestScore(player, 'great-run'), target: 2000 }),
  },
  {
    id: 'kingdom-founder',
    name: 'Kingdom Founder',
    description: 'Reach 5,000 population in Everbloom Kingdom.',
    hidden: false,
    games: ['everbloom-kingdom'],
    icon: '🏰',
    reward: { petals: 200, bloomCrystals: 1, items: [] },
    progress: (player) => {
      const population = Number(player.stats['everbloom-kingdom']?.bestScore ?? 0);
      return { current: population, target: 5000 };
    },
  },
  {
    id: 'chart-maker',
    name: 'Chart Maker',
    description: 'Win 10 adventures in Everbloom Adventures.',
    hidden: false,
    games: ['everbloom-adventures'],
    icon: '🗺️',
    reward: { petals: 180, bloomCrystals: 1, items: [] },
    progress: (player) => ({
      current: player.stats['everbloom-adventures']?.wins ?? 0,
      target: 10,
    }),
  },
  {
    id: 'united-striker',
    name: 'United Striker',
    description: 'Win 5 football matches in Cookie Runners United.',
    hidden: false,
    games: ['cru-football'],
    icon: '⚽',
    reward: { petals: 180, bloomCrystals: 1, items: [] },
    progress: (player) => ({ current: player.stats['cru-football']?.wins ?? 0, target: 5 }),
  },
  {
    id: 'trophy-cabinet',
    name: 'Trophy Cabinet',
    description: 'Reach level 10 in the Everbloom account.',
    hidden: false,
    games: ['great-run', 'everbloom-kingdom', 'everbloom-adventures', 'cru-football', 'everbloom-originals'],
    icon: '👑',
    reward: { petals: 250, bloomCrystals: 2, items: [] },
    progress: (player) => ({ current: player.level, target: 10 }),
  },
  {
    id: 'collector',
    name: 'Collector of Petals',
    description: 'Bank 10,000 petals.',
    hidden: false,
    games: ['great-run', 'everbloom-kingdom', 'everbloom-adventures', 'cru-football', 'everbloom-originals'],
    icon: '💰',
    reward: { petals: 0, bloomCrystals: 2, items: [] },
    progress: (player) => ({ current: player.petals, target: 10000 }),
  },
  {
    id: 'legend-legendary',
    name: 'Legendary Company',
    description: 'Unlock a legendary character.',
    hidden: true,
    games: ['great-run', 'everbloom-kingdom', 'everbloom-adventures', 'cru-football'],
    icon: '⭐',
    reward: { petals: 500, bloomCrystals: 3, items: [] },
    progress: (player) => ({
      current: player.unlockedCharacters.filter((id) => id.includes('astral') || id.includes('sovereign')).length,
      target: 1,
    }),
  },
  {
    id: 'speed-of-dawn',
    name: 'Speed of Dawn',
    description: 'Finish The Great Run in under 60 seconds with a score of 1,000+.',
    hidden: true,
    games: ['great-run'],
    icon: '🌅',
    reward: { petals: 300, bloomCrystals: 2, items: [] },
    progress: (player) => {
      const plays = player.stats['great-run']?.plays ?? 0;
      return { current: plays > 0 && bestScore(player, 'great-run') >= 1000 ? 1 : 0, target: 1 };
    },
  },
] as const;

const ACHIEVEMENT_INDEX = new Map(ACHIEVEMENT_DEFINITIONS.map((entry) => [entry.id, entry]));

export function getAchievementDefinition(id: string): AchievementDefinition | undefined {
  return ACHIEVEMENT_INDEX.get(id);
}

/**
 * Evaluate all achievements against a player profile.
 * Returns the full list with progress and unlock state, plus the ids newly
 * satisfied by this evaluation (i.e. unlocked but not yet recorded).
 */
export function evaluateAchievements(player: PlayerProfile): {
  achievements: Achievement[];
  newlyUnlocked: Achievement[];
} {
  const unlockedSet = new Set(player.unlockedAchievements);
  const achievements: Achievement[] = [];
  const newlyUnlocked: Achievement[] = [];

  for (const definition of ACHIEVEMENT_DEFINITIONS) {
    const progress = definition.progress(player);
    const satisfied = progress.current >= progress.target;
    const alreadyUnlocked = unlockedSet.has(definition.id);
    const achievement: Achievement = {
      id: definition.id,
      name: definition.name,
      description: definition.description,
      hidden: definition.hidden,
      games: [...definition.games],
      reward: definition.reward,
      icon: definition.icon,
      unlocked: satisfied,
      progress,
    };
    if (alreadyUnlocked) {
      achievement.unlocked = true;
      achievement.unlockedAt = player.lastSeenAt;
    } else if (satisfied) {
      newlyUnlocked.push(achievement);
    }
    achievements.push(achievement);
  }

  return { achievements, newlyUnlocked };
}

/** Hidden achievements are masked until they are unlocked. */
export function maskHidden(achievements: readonly Achievement[]): Achievement[] {
  return achievements.map((achievement) =>
    achievement.hidden && !achievement.unlocked
      ? {
          ...achievement,
          name: '???',
          description: 'A hidden achievement — keep playing to reveal it.',
        }
      : achievement,
  );
}
