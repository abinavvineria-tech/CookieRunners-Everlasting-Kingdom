import type { GameDescriptor, GameId } from './types.js';

/**
 * The authoritative catalog of every game in the universe.
 *
 * The dashboard renders its launcher straight from this list, and the build
 * management panel uses `packageName` to locate workspace artifacts.
 */
export const GAME_CATALOG: readonly GameDescriptor[] = [
  {
    id: 'great-run',
    title: 'Everbloom: The Great Run',
    shortTitle: 'The Great Run',
    tagline: 'Outrun the dusk across the Bloomfields.',
    description:
      'A 2D endless runner through the Everbloom wilds. Chain jumps, slide under brambles and gather petals as the kingdom falls away behind you.',
    genre: 'endless-runner',
    route: '/games/great-run',
    packageName: '@everbloom/great-run',
    artwork: '/art/great-run.svg',
    accent: '#2f6df6',
    status: 'shipped',
    tags: ['endless', 'runner', 'arcade', 'single-player'],
    saveSlots: 3,
  },
  {
    id: 'everbloom-kingdom',
    title: 'Everbloom Kingdom',
    shortTitle: 'Kingdom',
    tagline: 'Build a realm that blooms forever.',
    description:
      'A kingdom-building simulation. Raise halls and gardens, balance trade and happiness, and grow a realm that survives every season.',
    genre: 'simulation',
    route: '/games/kingdom',
    packageName: '@everbloom/kingdom',
    artwork: '/art/kingdom.svg',
    accent: '#c9a227',
    status: 'shipped',
    tags: ['simulation', 'strategy', 'building', 'idle'],
    saveSlots: 5,
  },
  {
    id: 'everbloom-adventures',
    title: 'Everbloom Adventures',
    shortTitle: 'Adventures',
    tagline: 'Quest the forgotten star-charts.',
    description:
      'A fantasy adventure RPG with turn-based duels, branching quests and a star-chart world map. Gather relics, grow your party and chart the Bloomlands.',
    genre: 'rpg',
    route: '/games/adventures',
    packageName: '@everbloom/adventures',
    artwork: '/art/adventures.svg',
    accent: '#7b4bd6',
    status: 'shipped',
    tags: ['rpg', 'quests', 'turn-based', 'story'],
    saveSlots: 5,
  },
  {
    id: 'cru-football',
    title: 'Cookie Runners United',
    shortTitle: 'CRU Football',
    tagline: 'One Run. One Dream. One United.',
    description:
      'Football and tournament management for Cookie Runners United. Pick your eleven, pick your tactics and take the United Stadium cup.',
    genre: 'sports',
    route: '/games/cru-football',
    packageName: '@everbloom/cru-football',
    artwork: '/art/cru-football.svg',
    accent: '#12a05c',
    status: 'shipped',
    tags: ['football', 'tournament', 'sports', 'squad'],
    saveSlots: 3,
  },
  {
    id: 'everbloom-originals',
    title: 'Everbloom Originals',
    shortTitle: 'Originals',
    tagline: 'A stage for ideas yet to bloom.',
    description:
      'An expandable platform for original game concepts. Each concept is a self-contained module with its own rules, art and progression hooks.',
    genre: 'platform',
    route: '/games/originals',
    packageName: '@everbloom/originals',
    artwork: '/art/originals.svg',
    accent: '#e0679a',
    status: 'platform',
    tags: ['platform', 'experimental', 'indie', 'sandbox'],
    saveSlots: 5,
  },
] as const;

const CATALOG_INDEX = new Map<GameId, GameDescriptor>(
  GAME_CATALOG.map((game) => [game.id, game]),
);

export function getGame(id: GameId): GameDescriptor {
  const game = CATALOG_INDEX.get(id);
  if (!game) {
    throw new Error(`Unknown game id: ${String(id)}`);
  }
  return game;
}

export function findGame(id: string): GameDescriptor | undefined {
  return CATALOG_INDEX.get(id as GameId);
}

export function listGames(): readonly GameDescriptor[] {
  return GAME_CATALOG;
}

/** Games that are full playable titles (excludes the Originals platform). */
export function listPlayableGames(): readonly GameDescriptor[] {
  return GAME_CATALOG.filter((game) => game.status !== 'platform');
}
