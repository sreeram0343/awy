import { expect, test } from "@playwright/test";

test("all nine customer views open", async ({ page }) => {
  const views = {
    assistant: /How can AWY help/,
    vehicles: /Verified Vehicle Catalog/,
    compare: /No Vehicles Selected for Comparison/,
    finance: /Deterministic Reducing-Balance EMI Planner/,
    test_drives: /Test Drive Requests/,
    my_vehicles: /^My Vehicles$/,
    ownership_support: /Ownership Support & Resolution/,
    history: /Conversation History/,
    settings: /Preferences & Privacy Controls/,
  };
  for (const [tab, heading] of Object.entries(views)) {
    await page.goto(`/assistant?tab=${tab}`);
    await expect(page.getByRole("heading", { name: heading })).toBeVisible();
  }
});

test("a catalog outage offers a retry and recovers live inventory", async ({ page }) => {
  const catalog = "**/api/v1/vehicles*";
  await page.route(catalog, route => route.fulfill({ status: 503 }));
  await page.goto("/assistant?tab=vehicles");
  await expect(page.getByText("The vehicle catalog is unavailable.", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: "View Specs" })).toHaveCount(0);
  await page.unroute(catalog);
  await page.getByRole("button", { name: "Retry" }).click();
  await expect(page.getByRole("heading", { name: "Swift", exact: true })).toBeVisible();
});

test("all twelve staff views open for the dealership manager", async ({ page }) => {
  const token = process.env.AWY_E2E_STAFF_TOKEN;
  if (!token) throw new Error("Issue the test dealership manager credential");
  await page.goto("/staff");
  await page.getByPlaceholder("Enter staff bearer token").fill(token);
  await page.getByRole("button", { name: "Sign In to Staff Portal" }).click();
  const views = {
    Overview: /Appointments Awaiting Confirmation/,
    Customers: /Verified Customers/,
    Leads: /Leads Pipeline/,
    Inventory: /Vehicle Inventory/,
    Appointments: /Test Drive Appointments/,
    "Service Requests": /Workshop Service Requests/,
    "Customer Complaints": /Customer Complaints & Escalations/,
    "Follow-ups": /Follow-up Tasks/,
    "Customer Intelligence": /Human Approval Queue/,
    "Agent Evaluation": /Multilingual Regression Benchmark/,
    Analytics: /Measured Agent Telemetry & Evaluations/,
    Administration: /System Diagnostics & Security Readiness/,
  };
  for (const [tab, heading] of Object.entries(views)) {
    await page.getByRole("button", { name: tab, exact: true }).click();
    await expect(page.getByRole("heading", { name: heading })).toBeVisible();
  }
  await expect(page.getByText("ready", { exact: true }).last()).toBeVisible();
});
