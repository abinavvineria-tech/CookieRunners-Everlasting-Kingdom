import type { CapacitorConfig } from '@capacitor/cli';

const config: CapacitorConfig = {
  appId: 'com.everbloom.gameuniverse',
  appName: 'Everbloom',
  webDir: 'packages/dashboard/dist',
  server: {
    androidScheme: 'https',
  },
};

export default config;
