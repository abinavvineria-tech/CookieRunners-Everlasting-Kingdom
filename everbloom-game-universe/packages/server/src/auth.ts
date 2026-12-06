import { createHash, randomBytes, scryptSync, timingSafeEqual } from 'node:crypto';

/**
 * Authentication primitives.
 *
 * Passwords are hashed with scrypt and a per-password random salt. Sessions
 * are opaque random tokens stored server-side — no JWT secret to leak.
 */

const SCRYPT_KEYLEN = 64;
const SCRYPT_COST = 16_384;
const SCRYPT_BLOCKSIZE = 8;
const SCRYPT_PARALLELIZATION = 1;

/** Hash a password into a self-describing `salt:hash` string. */
export function hashPassword(password: string): string {
  if (typeof password !== 'string' || password.length === 0) {
    throw new Error('Password must be a non-empty string.');
  }
  const salt = randomBytes(16);
  const derived = scryptSync(password, salt, SCRYPT_KEYLEN, {
    N: SCRYPT_COST,
    r: SCRYPT_BLOCKSIZE,
    p: SCRYPT_PARALLELIZATION,
  });
  return `scrypt$${SCRYPT_COST}$${SCRYPT_BLOCKSIZE}$${SCRYPT_PARALLELIZATION}$${salt.toString('base64')}$${derived.toString('base64')}`;
}

/** Verify a password against a stored hash, in constant time. */
export function verifyPassword(password: string, stored: string): boolean {
  try {
    const parts = stored.split('$');
    if (parts.length !== 6 || parts[0] !== 'scrypt') return false;
    const cost = Number(parts[1]);
    const blockSize = Number(parts[2]);
    const parallelization = Number(parts[3]);
    const salt = Buffer.from(parts[4] ?? '', 'base64');
    const expected = Buffer.from(parts[5] ?? '', 'base64');
    const derived = scryptSync(password, salt, expected.length, {
      N: cost,
      r: blockSize,
      p: parallelization,
    });
    if (derived.length !== expected.length) return false;
    return timingSafeEqual(derived, expected);
  } catch {
    return false;
  }
}

/** Generate an opaque session token. */
export function generateSessionToken(): string {
  return randomBytes(32).toString('base64url');
}

/** Deterministic hash used for the leaderboard player identifier. */
export function playerFingerprint(handle: string): string {
  return createHash('sha256').update(handle.trim().toLowerCase()).digest('hex').slice(0, 16);
}

/** Session lifetime: 30 days. */
export const SESSION_TTL_MS = 30 * 24 * 60 * 60 * 1000;

export function sessionExpiry(from: Date = new Date()): string {
  return new Date(from.getTime() + SESSION_TTL_MS).toISOString();
}

/** Validate handle format: 3-20 chars, letters/digits/underscore/dash. */
export function isValidHandle(handle: unknown): handle is string {
  return typeof handle === 'string' && /^[A-Za-z0-9_-]{3,20}$/.test(handle);
}

/** Validate email format. */
export function isValidEmail(email: unknown): email is string {
  return (
    typeof email === 'string' &&
    email.length <= 254 &&
    /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email)
  );
}

/** Minimum password strength: 8 characters. */
export function isValidPassword(password: unknown): password is string {
  return typeof password === 'string' && password.length >= 8 && password.length <= 200;
}
