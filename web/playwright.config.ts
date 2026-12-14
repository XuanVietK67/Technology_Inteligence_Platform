import { defineConfig, devices } from "@playwright/test";

const WEB_PORT = 3100;
const MOCK_URL = "http://127.0.0.1:4010";

export default defineConfig({
  testDir: "e2e",
  outputDir: "test-results",
  globalSetup: "./e2e/global-setup.ts",
  fullyParallel: true,
  reporter: [["list"]],
  use: {
    baseURL: `http://127.0.0.1:${WEB_PORT}`,
  },
  webServer: {
    command: `npm run build && npm run start -- -p ${WEB_PORT}`,
    url: `http://127.0.0.1:${WEB_PORT}`,
    timeout: 240_000,
    reuseExistingServer: false,
    env: { API_URL: MOCK_URL },
  },
  projects: [
    {
      name: "desktop",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1440, height: 900 },
      },
    },
    {
      name: "mobile",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 390, height: 844 },
      },
    },
  ],
});
