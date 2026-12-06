import type { GameId, InventoryItem, PlayerProfile } from './types.js';

/**
 * The shared inventory: consumables, boosters and equippable relics.
 * Items earned in one game are usable in any game that declares support.
 */

export const ITEM_CATALOG: readonly InventoryItem[] = [
  {
    id: 'petal-token',
    name: 'Petal Token',
    description: 'A pressed bloom token. Accepted by every Everbloom merchant.',
    rarity: 'common',
    quantity: 0,
    usableIn: ['great-run', 'everbloom-kingdom', 'everbloom-adventures', 'cru-football', 'everbloom-originals'],
    icon: '🌸',
    equippable: false,
    equipped: false,
  },
  {
    id: 'stamina-tonic',
    name: 'Stamina Tonic',
    description: 'Restores the run stamina bar during a Great Run session.',
    rarity: 'common',
    quantity: 0,
    usableIn: ['great-run'],
    icon: '🧪',
    equippable: false,
    equipped: false,
  },
  {
    id: 'garden-blueprint',
    name: 'Garden Blueprint',
    description: 'Unlocks one extra building plot in Everbloom Kingdom.',
    rarity: 'rare',
    quantity: 0,
    usableIn: ['everbloom-kingdom'],
    icon: '📜',
    equippable: false,
    equipped: false,
  },
  {
    id: 'star-fragment',
    name: 'Star Fragment',
    description: 'A shard of the forbidden star-charts, dropped by adventure bosses.',
    rarity: 'epic',
    quantity: 0,
    usableIn: ['everbloom-adventures', 'everbloom-originals'],
    icon: '✨',
    equippable: false,
    equipped: false,
  },
  {
    id: 'golden-boot',
    name: 'Golden Boot',
    description: 'A gilded running boot that shaves a little time off every sprint.',
    rarity: 'rare',
    quantity: 0,
    usableIn: ['great-run'],
    icon: '👟',
    equippable: true,
    equipped: false,
  },
  {
    id: 'captain-armband',
    name: 'Captain Armband',
    description: 'The armband of CRU captains. Earns a small bonus to team morale.',
    rarity: 'rare',
    quantity: 0,
    usableIn: ['cru-football'],
    icon: '🎽',
    equippable: true,
    equipped: false,
  },
  {
    id: 'sovereign-sigil',
    name: 'Sovereign Sigil',
    description: 'A gold-and-blue seal proving your standing in the Everbloom court.',
    rarity: 'legendary',
    quantity: 0,
    usableIn: ['everbloom-kingdom', 'everbloom-adventures', 'cru-football'],
    icon: '🔱',
    equippable: true,
    equipped: false,
  },
] as const;

const ITEM_INDEX = new Map(ITEM_CATALOG.map((item) => [item.id, item]));

export function getItem(id: string): InventoryItem | undefined {
  return ITEM_INDEX.get(id);
}

export function createItem(id: string, quantity = 1): InventoryItem {
  const definition = ITEM_INDEX.get(id);
  if (!definition) {
    throw new Error(`Unknown item id: ${id}`);
  }
  return { ...definition, quantity, usableIn: [...definition.usableIn] };
}

/** Add items to an inventory, merging with existing stacks. */
export function addItems(
  inventory: readonly InventoryItem[],
  additions: readonly InventoryItem[],
): InventoryItem[] {
  const merged = new Map<string, InventoryItem>();
  for (const item of inventory) {
    merged.set(item.id, { ...item, usableIn: [...item.usableIn] });
  }
  for (const addition of additions) {
    const existing = merged.get(addition.id);
    if (existing) {
      existing.quantity += addition.quantity;
    } else {
      merged.set(addition.id, { ...addition, usableIn: [...addition.usableIn] });
    }
  }
  return [...merged.values()];
}

/** Remove items; returns null when the player does not hold enough. */
export function removeItems(
  inventory: readonly InventoryItem[],
  removals: readonly InventoryItem[],
): InventoryItem[] | null {
  const next = inventory.map((item) => ({ ...item, usableIn: [...item.usableIn] }));
  for (const removal of removals) {
    const target = next.find((item) => item.id === removal.id);
    if (!target || target.quantity < removal.quantity) {
      return null;
    }
    target.quantity -= removal.quantity;
  }
  return next.filter((item) => item.quantity > 0);
}

/** Equip an item, unequipping whatever previously occupied its slot. */
export function equipItem(
  inventory: readonly InventoryItem[],
  itemId: string,
): InventoryItem[] {
  const target = inventory.find((item) => item.id === itemId);
  if (!target || !target.equippable || target.quantity <= 0) {
    return inventory.map((item) => ({ ...item }));
  }
  return inventory.map((item) => {
    if (!item.equippable) return { ...item };
    if (item.id === itemId) return { ...item, equipped: true };
    // Equippables are unique by slot; unequip others of the same kind.
    const sameSlot = item.usableIn.length === target.usableIn.length &&
      item.usableIn.every((game) => target.usableIn.includes(game));
    return sameSlot ? { ...item, equipped: false } : { ...item };
  });
}

/** Items usable in a given game. */
export function itemsForGame(
  inventory: readonly InventoryItem[],
  gameId: GameId,
): InventoryItem[] {
  return inventory.filter((item) => item.usableIn.includes(gameId) && item.quantity > 0);
}

/**
 * Spend soft currency on a character unlock.
 * Returns null when the player cannot afford it.
 */
export function canUnlockCharacter(player: PlayerProfile, unlockCost: number): boolean {
  return player.petals >= unlockCost;
}

/** Total count of items held, used for collection stats. */
export function totalItemCount(inventory: readonly InventoryItem[]): number {
  return inventory.reduce((sum, item) => sum + item.quantity, 0);
}

/** Rarity ordering used for sorting collections. */
const RARITY_ORDER = ['common', 'rare', 'epic', 'legendary'] as const;

export function rarityRank(rarity: InventoryItem['rarity']): number {
  return RARITY_ORDER.indexOf(rarity);
}
