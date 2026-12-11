import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 30000,
  reporter: [
    ["list"],
    ["json", { outputFile: "../.artifacts/browser-results.json" }],
  ],
  use: {
    baseURL: "http://127.0.0.1:8855",
    viewport: { width: 1440, height: 1000 },
    headless: true,
    launchOptions: { chromiumSandbox: true },
    trace: "retain-on-failure",
  },
  webServer: {
    command:
      "cd .. && OPENBLAS_NUM_THREADS=1 .venv/bin/python -m nextlot --data .artifacts/browser/workspace.sqlite",
    url: "http://127.0.0.1:8855/api/health",
    reuseExistingServer: false,
    timeout: 30000,
  },
});
