import { defineConfig, devices } from '@playwright/test';
import localServices from '../config/local-services.json' with {type: 'json'};

function testPort(name: string, fallback: string): string {
  const value = process.env[name] ?? fallback;
  if (!/^[1-9]\d{0,4}$/.test(value) || Number(value) > 65535) {
    throw new Error(`${name} must be a TCP port from 1 to 65535`);
  }
  return value;
}

const apiPort = testPort('MUSEUM_E2E_API_PORT', '8030');
const webPort = testPort('MUSEUM_E2E_WEB_PORT', '5183');
if (apiPort === webPort) throw new Error('E2E API and web ports must be distinct');
const host = localServices.host;
const baseURL = `http://${host}:${webPort}`;
export default defineConfig({
  testDir: './tests',
  timeout: 25_000,
  fullyParallel: true,
  workers: 3,
  reporter: 'list',
  use: { ...devices['Desktop Chrome'], baseURL, actionTimeout:5_000, reducedMotion: 'reduce', trace: 'retain-on-failure' },
  webServer: [
    {command:`../backend/.venv/bin/uvicorn app.main:app --app-dir ../backend --host ${host} --port ${apiPort}`,
      url:`http://${host}:${apiPort}/api/health`,reuseExistingServer:false},
    {command:`npm run dev -- --port ${webPort}`,url:baseURL,env:{MUSEUM_API_PORT:apiPort},reuseExistingServer:false},
  ],
});
