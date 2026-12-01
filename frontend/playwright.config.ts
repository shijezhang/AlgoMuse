import { defineConfig, devices } from '@playwright/test';

const baseURL = 'http://127.0.0.1:5183';
export default defineConfig({
  testDir: './tests',
  timeout: 25_000,
  fullyParallel: true,
  workers: 3,
  reporter: 'list',
  use: { ...devices['Desktop Chrome'], baseURL, actionTimeout:5_000, reducedMotion: 'reduce', trace: 'retain-on-failure' },
  webServer: [
    {command:'../backend/.venv/bin/uvicorn app.main:app --app-dir ../backend --host 127.0.0.1 --port 8030',
      url:'http://127.0.0.1:8030/api/health',reuseExistingServer:false},
    {command:'npm run dev -- --port 5183',url:baseURL,env:{MUSEUM_API_PORT:'8030'},reuseExistingServer:false},
  ],
});
