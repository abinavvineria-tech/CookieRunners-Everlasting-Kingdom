import type { Character, CharacterStats } from './types.js';

/**
 * The Everbloom character roster.
 *
 * Every character is an original creation of Everbloom Game Studio. Stats are
 * multipliers applied to the respective gameplay systems.
 */

const BASE: CharacterStats = { speed: 1, agility: 1, power: 1, luck: 1 };

function stats(partial: Partial<CharacterStats>): CharacterStats {
  return { ...BASE, ...partial };
}

export const CHARACTERS: readonly Character[] = [
  {
    id: 'pip-lily',
    name: 'Pip Lily',
    title: 'First Bloom',
    role: 'runner',
    rarity: 'common',
    unlockLevel: 1,
    unlockCost: 0,
    stats: stats({ speed: 1.05, agility: 1.1 }),
    description:
      'A bright young sprout who believes every sunrise is a fresh start. Pip is quick on their feet and fearless on narrow paths.',
    portrait: '/art/characters/pip-lily.svg',
  },
  {
    id: 'bramble-king',
    name: 'Bramble King',
    title: 'Thornwarden',
    role: 'any',
    rarity: 'common',
    unlockLevel: 1,
    unlockCost: 0,
    stats: stats({ power: 1.15, speed: 0.95 }),
    description:
      'A steady ruler who built the first stone walls of the kingdom. He does not sprint, but nothing passes him unexamined.',
    portrait: '/art/characters/bramble-king.svg',
  },
  {
    id: 'seraphina-vanilla',
    name: 'Seraphina Vanilla',
    title: 'Vanilla Herald',
    role: 'hero',
    rarity: 'rare',
    unlockLevel: 5,
    unlockCost: 250,
    stats: stats({ luck: 1.2, power: 1.05 }),
    description:
      'A radiant herald whose blessings travel further than her sword. Her spells carry a scent of warm vanilla and wild honey.',
    portrait: '/art/characters/seraphina-vanilla.svg',
  },
  {
    id: 'nimbus-courier',
    name: 'Nimbus',
    title: 'Storm Courier',
    role: 'athlete',
    rarity: 'rare',
    unlockLevel: 8,
    unlockCost: 400,
    stats: stats({ speed: 1.25, luck: 1.05 }),
    description:
      'The fastest courier on the Bloomfields, delivering royal decrees across storm clouds. Nimbus never delivers late and never loses a parcel.',
    portrait: '/art/characters/nimbus-courier.svg',
  },
  {
    id: 'gilded-petal',
    name: 'Gilded Petal',
    title: 'Bloom Chancellor',
    role: 'builder',
    rarity: 'epic',
    unlockLevel: 14,
    unlockCost: 900,
    stats: stats({ power: 1.3, luck: 1.15, speed: 0.98 }),
    description:
      'A chancellor who turned a single garden into a thriving capital. Their ledgers are written in gold leaf and balanced in bloom.',
    portrait: '/art/characters/gilded-petal.svg',
  },
  {
    id: 'shadow-ember',
    name: 'Shadow Ember',
    title: 'Lantern Thief',
    role: 'any',
    rarity: 'epic',
    unlockLevel: 20,
    unlockCost: 1400,
    stats: stats({ agility: 1.35, speed: 1.1, power: 0.9 }),
    description:
      'A masked collector who trades in secrets and rare lanterns. Kindness earns a bargain; greed earns a very bad night.',
    portrait: '/art/characters/shadow-ember.svg',
  },
  {
    id: 'astral-lily',
    name: 'Astral Lily',
    title: 'Star-Chart Keeper',
    role: 'hero',
    rarity: 'legendary',
    unlockLevel: 28,
    unlockCost: 2500,
    stats: stats({ luck: 1.4, agility: 1.2, power: 1.2 }),
    description:
      'Keeper of the forbidden star-charts, able to read the future in falling petals. Legendary in every sense the archive can measure.',
    portrait: '/art/characters/astral-lily.svg',
  },
  {
    id: 'everbloom-sovereign',
    name: 'The Everbloom Sovereign',
    title: 'One Everlasting Bloom',
    role: 'any',
    rarity: 'legendary',
    unlockLevel: 40,
    unlockCost: 5000,
    stats: stats({ speed: 1.25, agility: 1.25, power: 1.3, luck: 1.35 }),
    description:
      'The living symbol of the kingdom — a sovereign in whom the Bloomfields and the royal line finally meet. Earned, never given.',
    portrait: '/art/characters/everbloom-sovereign.svg',
  },
] as const;

const CHARACTER_INDEX = new Map(CHARACTERS.map((character) => [character.id, character]));

export function getCharacter(id: string): Character | undefined {
  return CHARACTER_INDEX.get(id);
}

export function listCharacters(): readonly Character[] {
  return CHARACTERS;
}

/** Characters the player may equip right now. */
export function unlockedCharacters(
  playerLevel: number,
  unlockedIds: readonly string[],
): Character[] {
  return CHARACTERS.filter(
    (character) =>
      unlockedIds.includes(character.id) ||
      (character.unlockLevel <= playerLevel && character.unlockCost === 0),
  );
}
