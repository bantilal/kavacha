import type { CapacitorConfig } from '@capacitor/cli';

const isDevBuild = process.env.CAP_DEV === '1' || process.env.CAP_DEV === 'true';

const config: CapacitorConfig = {
  appId: 'com.trackingsystem.kavach',
  appName: 'Kavach Host',
  webDir: 'dist',
  server: isDevBuild
    ? {
        androidScheme: 'http',
        cleartext: true,
        allowNavigation: ['10.0.2.2', 'localhost', '127.0.0.1'],
      }
    : {
        androidScheme: 'https',
      },
  android: isDevBuild
    ? {
        allowMixedContent: true,
      }
    : undefined,
};

export default config;
