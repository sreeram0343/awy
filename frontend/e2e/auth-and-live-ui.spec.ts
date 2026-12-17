import { expect, test } from "@playwright/test";

test("login page renders customer Google sign-in, guest continue, and staff sign-in", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: /Continue your automotive journey/i })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Customer Sign In" })).toHaveAttribute("aria-selected", "true");
  await expect(page.getByLabel("Keep me signed in on this device")).toBeChecked();
  await expect(page.getByRole("link", { name: /Continue as Guest to AWY/i })).toBeVisible();

  await page.getByRole("tab", { name: "Dealership Staff" }).click();
  await expect(page.getByRole("heading", { name: "Dealership Staff Sign In" })).toBeVisible();

  // Validation on empty submit
  await page.getByRole("button", { name: "Sign In to Staff Portal" }).click();
  await expect(page.getByText("Please enter your issued dealership staff credential.")).toBeVisible();

  // Show/hide password toggle
  const input = page.getByLabel("Staff Bearer Credential");
  await expect(input).toHaveAttribute("type", "password");
  await page.getByRole("button", { name: "Show credential" }).click();
  await expect(input).toHaveAttribute("type", "text");
  await page.getByRole("button", { name: "Hide credential" }).click();
  await expect(input).toHaveAttribute("type", "password");

  const token = process.env.AWY_E2E_STAFF_TOKEN;
  if (token) {
    await input.fill(token);
    await page.getByRole("button", { name: "Sign In to Staff Portal" }).click();
    await page.waitForURL("**/staff");
    await expect(page.getByText("AWY Dealership Operations")).toBeVisible();
  }
});

test("login page is responsive at mobile viewport without horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/login");
  await expect(page.getByRole("heading", { name: /Continue your automotive journey/i })).toBeVisible();
  const hasOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth
  );
  expect(hasOverflow).toBe(false);
});

test("live recommendation panel updates from discovery turns and live call panel opens", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(window, "SpeechRecognition", {
      value: class {
        onstart!: () => void;
        onresult!: (event: unknown) => void;
        onend!: () => void;
        start() {
          this.onstart();
        }
        abort() {}
      },
    });
  });

  await page.goto("/assistant");
  await expect(page.getByLabel("Live Recommendations and Discovery Profile")).toBeVisible();

  const mute = page.getByRole("button", { name: "Mute Audio", exact: true });
  if (await mute.isVisible()) await mute.click();

  const input = page.getByPlaceholder(/Tell me about your travel/);
  await input.fill("I want an automatic SUV under 15 lakh");
  await Promise.all([
    page.waitForResponse("**/api/v1/voice/text"),
    input.press("Enter"),
  ]);

  const panel = page.getByLabel("Live Recommendations and Discovery Profile");
  await expect(panel.getByText("SUV", { exact: true })).toBeVisible();
  await expect(panel.getByText("Automatic", { exact: true })).toBeVisible();
  await expect(panel.getByText("₹15 Lakh", { exact: true })).toBeVisible();

  await page.getByLabel("Speak to AWY").click();
  await expect(page.getByLabel("Live Call Agent Interface")).toBeVisible();
  await page.getByText("End call").click();
  await expect(page.getByLabel("Live Call Agent Interface")).toHaveCount(0);
});
