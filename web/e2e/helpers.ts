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

// Upload the fixture book and generate every section (cached after the first run).
export async function generatedBook(page: Page): Promise<void> {
  await page.goto("/#/library");
  await page.getByTestId("upload-input").setInputFiles(fixtureEpub());
  await expect(page.getByRole("button", { name: "Estimate cost" })).toBeVisible();
  await page.getByRole("button", { name: "Estimate cost" }).click();
  await page.getByRole("button", { name: "Start generating" }).click();
  await expect(page.getByTestId("job-result")).toContainText("Done.", { timeout: 15_000 });
}
