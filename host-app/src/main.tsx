import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { SplashScreen } from '@capacitor/splash-screen'
import App from './App'
import StartupErrorScreen from './screens/StartupErrorScreen'
import { STARTUP_TIMEOUT_MS, resolveStartup, startupLog } from './startup'
import './style.css'

const rootElement = document.getElementById('app');
if (!rootElement) throw new Error('Root element #app not found');
const root = ReactDOM.createRoot(rootElement);

let splashHidden = false;
async function hideSplash(): Promise<void> {
  if (splashHidden) return;
  splashHidden = true;
  try { await SplashScreen.hide(); startupLog('splash', 'hidden'); }
  catch (e) { startupLog('splash', `failed:${e instanceof Error ? e.message : 'unknown'}`); }
}

let settled = false;
const startupTimeout = window.setTimeout(() => {
  if (settled) return;
  settled = true;
  startupLog('timeout', `${STARTUP_TIMEOUT_MS}ms`);
  root.render(<StartupErrorScreen message={`Startup timed out after ${STARTUP_TIMEOUT_MS / 1000} seconds.`} />);
  void hideSplash();
}, STARTUP_TIMEOUT_MS);

async function boot(): Promise<void> {
  try {
    const startup = await resolveStartup();
    if (settled) return;
    settled = true;
    root.render(
      <React.StrictMode>
        <QueryClientProvider client={new QueryClient()}>
          <BrowserRouter><App startup={startup} /></BrowserRouter>
        </QueryClientProvider>
      </React.StrictMode>
    );
    startupLog('render', 'first');
  } catch (e) {
    if (settled) return;
    settled = true;
    root.render(<StartupErrorScreen message={e instanceof Error ? e.message : String(e)} />);
  } finally {
    window.clearTimeout(startupTimeout);
  }
}

// Splash is always hidden after the first render (or the error screen), never left up.
void boot().finally(() => { void hideSplash(); });
