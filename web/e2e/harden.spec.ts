import { expect, test } from "@playwright/test";
import { generatedBook } from "./helpers";

async function startQuestions(page: import("@playwright/test").Page) {
  await page.goto("/#/today");
  await page.getByRole("button", { name: "Start" }).click();
  await page.getByRole("button", { name: "Start questions" }).click();
  await expect(page.getByTestId("card")).toBeVisible();
}

test("answers given offline sync when back online", async ({ page, context }) => {
  await generatedBook(page);
  await startQuestions(page);
  await context.setOffline(true);
  const card = page.getByTestId("card");
  await card.getByRole("listitem").first().getByRole("button").click(); // the right answer
  await card.getByRole("button", { name: "Good" }).click();
  await expect(page.getByTestId("pending-banner")).toContainText("1 answer waiting");
  await expect(page.getByText("2 / ")).toBeVisible();
  await context.setOffline(false);
  await expect(page.getByTestId("pending-banner")).toBeHidden({ timeout: 10_000 });
});

test("flag a card: it is skipped and a replacement is generated", async ({ page }) => {
  await generatedBook(page);
  await startQuestions(page);
  const before = await page.getByText(/^\d+ \/ \d+$/).textContent();
  await page.getByTestId("card").getByRole("button", { name: "Flag" }).click();
  const sheet = page.getByRole("dialog", { name: "Flag this item" });
  await sheet.getByLabel("What's wrong").fill("two options are right");
  await sheet.getByRole("button", { name: "Flag it" }).click();
  await expect(page.getByText(/^\d+ \/ \d+$/)).not.toHaveText(before ?? "");
});

test("placement quiz skips lessons answered right", async ({ page }) => {
  await generatedBook(page);
  await page.getByRole("link", { name: /placement quiz/ }).click();
  await page.getByTestId("placement-chapters").getByRole("button").first().click();
  await expect(page.getByRole("radio").first()).toBeVisible();
  const names = await page
    .locator("input[type=radio]")
    .evaluateAll((els) => [...new Set(els.map((e) => (e as HTMLInputElement).name))]);
  for (const name of names) {
    await page.locator(`input[name="${name}"]`).first().check(); // the fake puts the answer first
  }
  await page.getByRole("button", { name: "See what I can skip" }).click();
  await expect(page.getByTestId("placement-result")).toContainText("will be skipped");
});

test("stats screen shows the numbers", async ({ page }) => {
  await generatedBook(page);
  await page.goto("/#/stats");
  await expect(page.getByTestId("stats")).toContainText("Streak");
  await expect(page.getByTestId("stats")).toContainText("Passed the check first time");
});
