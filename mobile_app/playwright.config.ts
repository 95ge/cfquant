import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests', testMatch: '**/*.browser.spec.ts', fullyParallel: false,
  timeout: 30000, retries: 0, workers: 1,
  use: { baseURL: 'http://127.0.0.1:5178', viewport: { width: 390, height: 844 },
    launchOptions: { executablePath: process.env.CFQUANT_CHROMIUM_EXECUTABLE },
    screenshot: 'only-on-failure', trace: 'retain-on-failure' },
  webServer: { command: 'npm run dev', url: 'http://127.0.0.1:5178', reuseExistingServer: !process.env.CI },
});
