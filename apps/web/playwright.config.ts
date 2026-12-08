import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 45000,
  workers: 1,
  use: { baseURL: process.env.TEST_WEB_ORIGIN ?? "http://localhost:13000", browserName: "chromium" },
});
