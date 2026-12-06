/**
 * Everbloom design tokens.
 *
 * Royal blue, gold and white, with magical-flower accents. These tokens are
 * mirrored by the CSS custom properties in the dashboard stylesheet and by the
 * Phaser scene palettes, so every game in the universe shares one identity.
 */

export const EVERBLOOM_THEME = {
  royal: {
    name: 'Royal',
    colors: {
      /** Deep royal blue — primary surfaces and night scenes. */
      royalBlue: '#0b2a6f',
      royalBlueBright: '#2f6df6',
      royalBlueDeep: '#061a4a',
      /** Everbloom gold — currency, crowns, highlights. */
      gold: '#c9a227',
      goldBright: '#f2c94c',
      goldDeep: '#8a6d14',
      /** Purity white — primary text and snow fields. */
      white: '#ffffff',
      offWhite: '#f4f7ff',
      /** Magical flowers. */
      petalPink: '#e0679a',
      petalViolet: '#7b4bd6',
      petalMint: '#5fd6b4',
      /** Semantic. */
      success: '#12a05c',
      warning: '#e8a33d',
      danger: '#d64545',
      ink: '#08122e',
      inkSoft: '#1b2b55',
    },
    gradients: {
      sky: ['#0b2a6f', '#2f6df6', '#f2c94c'],
      bloom: ['#e0679a', '#7b4bd6', '#5fd6b4'],
      panel: ['#0f2a5c', '#132f6b'],
    },
  },
  twilight: {
    name: 'Twilight',
    colors: {
      royalBlue: '#140f3a',
      royalBlueBright: '#5b4bd6',
      royalBlueDeep: '#0a0725',
      gold: '#c9a227',
      goldBright: '#f2c94c',
      goldDeep: '#8a6d14',
      white: '#f7f4ff',
      offWhite: '#eae5ff',
      petalPink: '#ff8fc0',
      petalViolet: '#9b7bff',
      petalMint: '#6ef0cd',
      success: '#12a05c',
      warning: '#e8a33d',
      danger: '#e05c5c',
      ink: '#0a0725',
      inkSoft: '#241a52',
    },
    gradients: {
      sky: ['#140f3a', '#5b4bd6', '#f2c94c'],
      bloom: ['#ff8fc0', '#9b7bff', '#6ef0cd'],
      panel: ['#1b1350', '#241a52'],
    },
  },
  daylight: {
    name: 'Daylight',
    colors: {
      royalBlue: '#16408f',
      royalBlueBright: '#3f7dff',
      royalBlueDeep: '#0c2a63',
      gold: '#b8901f',
      goldBright: '#e8bd45',
      goldDeep: '#7a6013',
      white: '#ffffff',
      offWhite: '#f7f9ff',
      petalPink: '#d95c8e',
      petalViolet: '#6c3fc4',
      petalMint: '#43bd9c',
      success: '#0e8c50',
      warning: '#cf8c26',
      danger: '#c53b3b',
      ink: '#10224a',
      inkSoft: '#2c3f70',
    },
    gradients: {
      sky: ['#8ec5ff', '#3f7dff', '#f7f9ff'],
      bloom: ['#f7b8d0', '#c3a9f5', '#a8e6d4'],
      panel: ['#ffffff', '#f2f6ff'],
    },
  },
} as const;

export type ThemeName = keyof typeof EVERBLOOM_THEME;

export const THEME_NAMES = Object.keys(EVERBLOOM_THEME) as ThemeName[];

export function getTheme(name: ThemeName = 'royal') {
  return EVERBLOOM_THEME[name];
}

/**
 * Colour-blind friendly palette variants.
 * The runner, kingdom and football games use these when the player enables a
 * colour-blind mode in settings, so obstacles never rely on hue alone.
 */
export const COLORBLIND_PALETTES = {
  off: {
    obstacle: '#d64545',
    collectible: '#f2c94c',
    player: '#ffffff',
    ally: '#5fd6b4',
  },
  protanopia: {
    obstacle: '#1f4fd8',
    collectible: '#f0a500',
    player: '#ffffff',
    ally: '#2aa7d8',
  },
  deuteranopia: {
    obstacle: '#1565c0',
    collectible: '#ffa000',
    player: '#ffffff',
    ally: '#00acc1',
  },
  tritanopia: {
    obstacle: '#d81b60',
    collectible: '#ffb300',
    player: '#ffffff',
    ally: '#7cb342',
  },
} as const;

export type ColorBlindMode = keyof typeof COLORBLIND_PALETTES;

export function paletteFor(mode: ColorBlindMode = 'off') {
  return COLORBLIND_PALETTES[mode] ?? COLORBLIND_PALETTES.off;
}

/** Shared spacing scale (in pixels) used by dashboard and game HUDs. */
export const SPACING = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 40,
  xxl: 64,
} as const;

/** Minimum touch target size for accessible controls. */
export const MIN_TOUCH_TARGET = 44;
