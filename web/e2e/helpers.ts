import { expect, type Page } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

// Builds a fixture EPUB with the Python test helpers.
export function fixtureEpub(): string {
  const dir = mkdtempSync(join(tmpdir(), "bookdrill-e2e-book-"));
  const path = join(dir, "notes.epub");
  const code = `from pathlib import Path; from tests.fixtures.books import build_epub; build_epub(Path(${JSON.stringify(path)}))`;
  execFileSync("uv", ["run", "python", "-c", code], { cwd: "..", stdio: "ignore" });
  return path;
}

// Wipe the e2e server's database so a test starts from nothing.
export async function resetServer(page: Page): Promise<void> {
  const res = await page.request.post("/api/_test/reset");
  expect(res.ok()).toBe(true);
}

// Upload the fixture book and generate every section, on a clean database.
export async function generatedBook(page: Page): Promise<void> {
  await resetServer(page);
  await page.goto("/#/library");
  await page.getByTestId("upload-input").setInputFiles(fixtureEpub());
  await expect(page.getByRole("button", { name: "Estimate cost" })).toBeVisible();
  await page.getByRole("button", { name: "Estimate cost" }).click();
  await page.getByRole("button", { name: "Start generating" }).click();
  await expect(page.getByTestId("job-result")).toContainText("Done.", { timeout: 15_000 });
}
