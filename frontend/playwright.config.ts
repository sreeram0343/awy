import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  use: { browserName: "chromium", baseURL: "http://127.0.0.1:3000" },
  webServer: [
    {
      cwd: "..",
      command: "python -m uvicorn app.main:app --host 127.0.0.1 --port 8100",
      url: "http://127.0.0.1:8100/api/v1/health/ready",
      timeout: 120_000,
    },
    {
      command: "npm run start -- --hostname 127.0.0.1 --port 3000",
      url: "http://127.0.0.1:3000",
    },
  ],
});
