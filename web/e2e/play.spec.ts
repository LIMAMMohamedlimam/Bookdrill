import { expect, test } from "@playwright/test";
import { generatedBook } from "./helpers";

test("a lesson's diagram explains a box when tapped", async ({ page }) => {
  await generatedBook(page);
  await page.getByTestId("roadmap").getByRole("link").first().click();
  const diagram = page.getByTestId("diagram");
  await expect(diagram).toBeVisible();
  await diagram.getByRole("button").first().click();
  await expect(page.getByTestId("diagram-explanation")).toBeVisible();
});

test("play an incident: a wrong turn, try again, finish", async ({ page }) => {
  await generatedBook(page);
  await page
    .getByTestId("roadmap")
    .getByRole("link", { name: /Incident:/ })
    .first()
    .click();
  const incident = page.getByTestId("incident");
  await expect(incident).toContainText("Alert");
  await incident.getByRole("button", { name: "Restart every node at once" }).click();
  await incident.getByRole("button", { name: "Try again" }).click();
  await incident.getByRole("button", { name: "Check replication lag on the followers" }).click();
  await incident.getByRole("button", { name: "Continue" }).click();
  await incident.getByRole("button", { name: "Read the user's own data from the leader" }).click();
  await incident.getByRole("button", { name: "Finish" }).click();
  await expect(page.getByTestId("incident-done")).toContainText("after a wrong turn");
  await page.getByRole("button", { name: "Done" }).click();
  await expect(page.getByTestId("incident-saved")).toBeVisible();
});
