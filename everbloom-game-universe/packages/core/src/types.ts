/**
 * Core domain types for the Everbloom Game Universe.
 *
 * Everything in this module is pure data + pure functions so it can be shared
 * verbatim between the browser dashboard, the Phaser games and the Node API.
 */

/** Stable identifiers for every game in the universe. */
export type GameId =
  | 'great-run'
  | 'everbloom-kingdom'
  | 'everbloom-adventures'
  | 'cru-football'
  | 'everbloom-originals';

/** The four playable modes plus the expandable Originals platform. */
export const GAME_IDS: readonly GameId[] = [
  'great-run',
  'everbloom-kingdom',
  'everbloom-adventures',
  'cru-football',
  'everbloom-originals',
] as const;

/** How a game session reports its result back to the shared progression layer. */
export type GameGenre = 'endless-runner' | 'simulation' | 'rpg' | 'sports' | 'platform';

export interface GameDescriptor {
  id: GameId;
  title: string;
  shortTitle: string;
  tagline: string;
  description: string;
  genre: GameGenre;
  /** Route inside the dashboard that launches this game. */
  route: string;
  /** Workspace package name, used by build management. */
  packageName: string;
  /** Original in-house artwork shipped with the project. */
  artwork: string;
  accent: string;
  /** Whether this entry is a shipping title or a platform for future concepts. */
  status: 'shipped' | 'in-development' | 'platform';
  tags: readonly string[];
  /** Maximum number of local save slots the game supports. */
  saveSlots: number;
}

/** Difficulty tiers used by leaderboards so scores stay comparable. */
export type Difficulty = 'easy' | 'normal' | 'hard' | 'legendary';

export interface PlayerProfile {
  id: string;
  handle: string;
  displayName: string;
  /** Royal-blue/gold/white theme identity. */
  avatar: string;
  title: string;
  /** Shared account level, driven by XP earned across every game. */
  level: number;
  /** Lifetime XP total across every game. */
  xp: number;
  /** XP carried into the current level. */
  xpIntoLevel: number;
  /** XP required to advance from the current level to the next. */
  xpToNextLevel: number;
  /** Soft currency, spendable in the shared inventory shop. */
  petals: number;
  /** Premium currency, awarded by achievements and challenges. */
  bloomCrystals: number;
  createdAt: string;
  lastSeenAt: string;
  /** Per-game play statistics, keyed by game id. */
  stats: Record<GameId, GameStats>;
  unlockedCharacters: string[];
  unlockedAchievements: string[];
  equippedCharacter: string;
  settings: PlayerSettings;
}

export interface GameStats {
  plays: number;
  bestScore: number;
  totalScore: number;
  totalPlaytimeSeconds: number;
  wins: number;
  losses: number;
  /** Highest tier reached, for progression gating. */
  highestDifficulty: Difficulty;
  updatedAt: string;
}

export interface PlayerSettings {
  /** Master and per-track volumes, 0..1. */
  masterVolume: number;
  musicVolume: number;
  sfxVolume: number;
  /** Accessibility options honoured by every game. */
  reducedMotion: boolean;
  highContrast: boolean;
  colorBlindMode: 'off' | 'protanopia' | 'deuteranopia' | 'tritanopia';
  screenShake: boolean;
  showFps: boolean;
  locale: string;
  theme: 'royal' | 'twilight' | 'daylight';
}

export interface Character {
  id: string;
  name: string;
  title: string;
  role: 'runner' | 'builder' | 'hero' | 'athlete' | 'any';
  rarity: 'common' | 'rare' | 'epic' | 'legendary';
  /** Unlock requirement in the shared progression economy. */
  unlockLevel: number;
  unlockCost: number;
  /** Base stats used by the games that reference this character. */
  stats: CharacterStats;
  description: string;
  portrait: string;
}

export interface CharacterStats {
  /** Multiplier applied to movement speed. */
  speed: number;
  /** Multiplier applied to jump strength / vertical mobility. */
  agility: number;
  /** Multiplier applied to damage or productivity. */
  power: number;
  /** Multiplier applied to score gain. */
  luck: number;
}

export interface Achievement {
  id: string;
  name: string;
  description: string;
  /** Hidden achievements are revealed only once unlocked. */
  hidden: boolean;
  /** Games whose play counts toward this achievement. */
  games: GameId[];
  /** Reward granted once on unlock. */
  reward: { petals: number; bloomCrystals: number; items: InventoryItem[] };
  /** Icons/emoji art used by the dashboard. */
  icon: string;
  /** True when the unlock condition is currently satisfied. */
  unlocked: boolean;
  unlockedAt?: string;
  /** Progress toward the unlock condition, when trackable. */
  progress: { current: number; target: number };
}

export interface InventoryItem {
  id: string;
  name: string;
  description: string;
  rarity: 'common' | 'rare' | 'epic' | 'legendary';
  /** How many the player owns. */
  quantity: number;
  /** Games the item may be used in. */
  usableIn: GameId[];
  icon: string;
  /** Items that can be equipped rather than consumed. */
  equippable: boolean;
  /** Currently equipped slot, when equippable. */
  equipped: boolean;
}

export interface LeaderboardEntry {
  id: string;
  gameId: GameId;
  difficulty: Difficulty;
  playerId: string;
  playerHandle: string;
  playerAvatar: string;
  score: number;
  /** Optional secondary sort metric, e.g. distance or goals. */
  detail: string;
  achievedAt: string;
  /** Position in the leaderboard, 1-based. */
  rank: number;
}

export interface LeaderboardQuery {
  gameId: GameId;
  difficulty: Difficulty;
  limit: number;
}

export interface SaveSlot {
  id: string;
  gameId: GameId;
  playerId: string;
  slot: number;
  label: string;
  /** Schema version so old saves can be migrated. */
  version: number;
  /** Opaque, game-specific state blob. */
  state: Record<string, unknown>;
  /** Summary shown in the save browser without loading the game. */
  summary: Record<string, string | number | boolean>;
  createdAt: string;
  updatedAt: string;
  playtimeSeconds: number;
}

export interface BuildRecord {
  id: string;
  gameId: GameId;
  /** Semver-ish build identifier. */
  version: string;
  /** Git commit the build was produced from, when known. */
  commit: string;
  /** Which target the build was produced for. */
  target: 'web' | 'android' | 'all';
  status: 'queued' | 'building' | 'ready' | 'failed' | 'published';
  artifactPath: string;
  artifactSizeBytes: number;
  createdAt: string;
  notes: string;
}

export interface PublishStatus {
  gameId: GameId;
  /** Where the build has been published. */
  target: 'web' | 'android' | 'sekai';
  state: 'draft' | 'in-review' | 'published' | 'rejected' | 'unpublished';
  version: string;
  /** Public URL once published, empty while private. */
  url: string;
  updatedAt: string;
  notes: string;
}

export interface SessionResult {
  gameId: GameId;
  score: number;
  difficulty: Difficulty;
  playtimeSeconds: number;
  won: boolean;
  /** XP awarded for the session. */
  xpEarned: number;
  petalsEarned: number;
  bloomCrystalsEarned: number;
  /** Items dropped by the run. */
  itemsDropped: InventoryItem[];
  /** Arbitrary per-game statistics persisted to the profile. */
  stats: Record<string, number | string | boolean>;
}

/** A user account. Password material never lives in this type. */
export interface Account {
  id: string;
  handle: string;
  email: string;
  displayName: string;
  passwordHash: string;
  createdAt: string;
}

export interface AuthSession {
  token: string;
  player: PlayerProfile;
  expiresAt: string;
}

export interface ApiError {
  error: string;
  message: string;
  status: number;
}
