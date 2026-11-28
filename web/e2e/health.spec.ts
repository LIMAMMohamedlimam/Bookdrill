import { expect, test } from "@playwright/test";

test("shows the API health", async ({ page }) => {
  await page.goto("/#/settings");
  await expect(page.getByTestId("health")).toContainText("API ok");
});
