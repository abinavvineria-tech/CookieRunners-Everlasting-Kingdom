import type { SessionResult } from '@everbloom/core';
export interface GameMountOptions { onSession?: (result: SessionResult) => void; }
export interface GameMount { destroy: () => void; getResult: () => SessionResult | null; }
