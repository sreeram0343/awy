import { expect, test } from "@playwright/test";

test("all customer views open", async ({ page }) => {
  const views = {
    assistant: /Voice assistant/,
    finance: /Finance & EMI/,
    test_drives: /Test Drive Requests/,
    my_vehicles: /^My Vehicles$/,
    ownership_support: /Ownership Support & Resolution/,
    history: /Conversation history/,
    settings: /Profile & settings/,
  };
  for (const [tab, heading] of Object.entries(views)) {
    await page.goto(`/assistant?tab=${tab}`);
    await expect(page.getByRole("heading", { name: heading })).toBeVisible();
  }
});

test("legacy vehicle links start a conversation without loading inventory", async ({ page }) => {
  const inventory: string[] = [];
  page.on("request", request => {
    if (request.url().includes("/api/v1/vehicles")) inventory.push(request.url());
  });
  for (const tab of ["vehicles", "catalogue", "catalog", "compare", "verified-catalogue"]) {
    await page.goto("/assistant?tab=" + tab);
    await expect(page.getByLabel("Speak to AWY")).toBeVisible();
    await expect(page.getByText(/catalogue?|explore vehicles|verified inventory/i)).toHaveCount(0);
  }
  await expect(page.getByText('Start a voice call')).toBeVisible();
  await expect(page.getByRole("button", { name: "View Specs" })).toHaveCount(0);
  expect(inventory).toEqual([]);
});

test("all staff views open for the dealership manager", async ({ page }) => {
  const token = process.env.AWY_E2E_STAFF_TOKEN;
  if (!token) throw new Error("Issue the test dealership manager credential");
  await page.goto("/staff");
  await page.getByPlaceholder("Enter staff bearer token").fill(token);
  await page.getByRole("button", { name: "Sign In to Staff Portal" }).click();
  const views = {
    Overview: /Appointments Awaiting Confirmation/,
    Customers: /Verified Customers/,
    Leads: /Leads Pipeline/,
    Appointments: /Test Drive Appointments/,
    "Service Requests": /Workshop Service Requests/,
    "Customer Complaints": /Customer Complaints & Escalations/,
    "Follow-ups": /Follow-up Tasks/,
    "Customer Intelligence": /Human Approval Queue/,
    "Agent Evaluation": /Multilingual Regression Benchmark/,
    Analytics: /Measured Agent Telemetry & Evaluations/,
    Administration: /System Diagnostics & Security Readiness/,
  };
  for (const width of [1440, 390]) {
    await page.setViewportSize({width, height:850});
    for (const [tab, heading] of Object.entries(views)) {
      await page.getByRole("button", { name: tab, exact: true }).click();
      await expect(page.getByRole("heading", { name: heading })).toBeVisible();
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth), {message:tab}).toBeLessThanOrEqual(width);
    }
  }
  await expect(page.getByText("ready", { exact: true }).last()).toBeVisible();
});
