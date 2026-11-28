import { expect, test } from "@playwright/test";
import { generatedBook } from "./helpers";

test("daily session: read a lesson, answer its questions, open a source", async ({ page }) => {
  await generatedBook(page);
  await page.goto("/#/today");
  await expect(page.getByTestId("today-plan")).toContainText("New lesson");
  await page.getByRole("button", { name: "Start" }).click();

  await expect(page.getByTestId("lesson")).toBeVisible();
  await page.getByRole("button", { name: "Start questions" }).click();

  // The fake provider always puts the right answer first.
  const card = page.getByTestId("card");
  await card
    .getByRole("button")
    .filter({ hasText: /\(1\)$|./ })
    .nth(1)
    .click();
  await expect(card).toContainText("Correct.");

  await card.getByRole("button", { name: "Source" }).click();
  const sheet = page.getByRole("dialog", { name: "Source" });
  await expect(sheet.locator("mark")).toBeVisible();
  await sheet.getByRole("button", { name: "Close" }).click();

  await card.getByRole("button", { name: "Good" }).click();
  await expect(page.getByText("2 / 8")).toBeVisible();
});

test("open a later lesson from the roadmap", async ({ page }) => {
  await generatedBook(page);
  const roadmap = page.getByTestId("roadmap");
  await roadmap.getByRole("link").filter({ hasNotText: "Incident" }).nth(3).click();
  await expect(page.getByTestId("lesson")).toBeVisible();
  await page.getByRole("button", { name: /Practice/ }).click();
  await expect(page.getByTestId("card")).toBeVisible();
});
