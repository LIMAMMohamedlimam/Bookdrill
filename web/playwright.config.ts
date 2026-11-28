import { defineConfig, devices } from "@playwright/test";

// The e2e run starts the API on a throwaway data dir with a seeded sample book,
// then the Vite dev server in front of it.
export default defineConfig({
  testDir: "e2e",
  timeout: 30_000,
  workers: 1, // one shared API server and database
  use: { baseURL: "http://127.0.0.1:5174" },
  projects: [{ name: "pixel7", use: { ...devices["Pixel 7"] } }],
  webServer: [
    {
      command: "cd .. && uv run python -m tests.e2e_server --port 8765",
      url: "http://127.0.0.1:8765/api/healthz",
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: "pnpm exec vite --port 5174 --strictPort",
      url: "http://127.0.0.1:5174",
      env: { BOOKDRILL_API: "http://127.0.0.1:8765" },
      reuseExistingServer: false,
      timeout: 60_000,
    },
  ],
});
