import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

// Builds a fixture EPUB with the Python test helpers.
function fixtureEpub(): string {
  const dir = mkdtempSync(join(tmpdir(), "bookdrill-e2e-book-"));
  const path = join(dir, "notes.epub");
  execFileSync(
    "uv",
    [
      "run",
      "python",
      "-c",
      `from pathlib import Path; from tests.fixtures.books import build_epub; build_epub(Path(${JSON.stringify(path)}))`,
    ],
    { cwd: "..", stdio: "ignore" },
  );
  return path;
}

test("upload a book, see its TOC, rename a section", async ({ page }) => {
  await page.goto("/#/library");
  await page.getByTestId("upload-input").setInputFiles(fixtureEpub());
  const toc = page.getByTestId("toc");
  await expect(toc).toContainText("Leaders and Followers");
  await expect(page.getByLabel("Include Index")).not.toBeChecked();

  await toc.getByRole("button", { name: "Handling Node Outages" }).click();
  const dialog = page.getByRole("dialog", { name: "Edit section" });
  await dialog.getByRole("textbox").fill("Failover");
  await dialog.getByRole("button", { name: "Rename" }).click();
  await expect(toc.getByRole("button", { name: "Failover" })).toBeVisible();
});
