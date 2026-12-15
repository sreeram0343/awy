import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

test("a customer can request a test drive visible to dealership staff", async ({ page, browser }) => {
  const credential = process.env.AWY_E2E_STAFF_TOKEN;
  if (!credential) throw new Error("Issue an AWY_E2E_STAFF_TOKEN for the disposable dealership first.");

  const customer = `Browser Test ${randomUUID()}`;
  const date = new Date(Date.now() + 7 * 86400_000).toISOString().slice(0, 10);
  const slot = "11:30 AM";

  const vehicle = "Swift";
  await page.goto("/assistant?tab=test_drives");
  await page.getByLabel("Vehicle model").fill(vehicle);
  await page.getByPlaceholder("Your full name").fill(customer);
  await page.getByPlaceholder("+91 98470 00000").fill("9000000000");
  await page.locator('input[type="date"]').fill(date);
  await page.locator("select").filter({ has: page.getByRole("option", { name: slot }) }).selectOption(slot);
  const submit = page.getByRole("button", { name: "Submit Test-Drive Request" });
  await expect(submit).toBeDisabled();
  await page.getByLabel(/I provide consent/).check();
  await page.getByLabel(/I also consent to a sales follow-up/).check();
  const [booking] = await Promise.all([
    page.waitForResponse("**/leads/appointments/request"),
    submit.click(),
  ]);
  expect(booking.ok()).toBeTruthy();
  expect(booking.request().postDataJSON().vehicle_model).toBe(vehicle);
  expect((await booking.json()).data.status).toBe("requested");
  await expect(page.getByText(/Request submitted with status/)).toBeVisible();

  const staff = await browser.newPage();
  try {
    await staff.goto(new URL("/staff", page.url()).href);
    await expect(staff.getByRole("button", { name: "Appointments", exact: true })).toHaveCount(0);
    await staff.getByPlaceholder("Enter staff bearer token").fill(credential);
    await staff.getByRole("button", { name: "Sign In to Staff Portal" }).click();
    async function verifyAppointment() {
      await staff.getByRole("button", { name: "Appointments", exact: true }).click();
      const row = staff.getByRole("group", { name: `Test drive for ${customer}`, exact: true });
      await expect(row).toContainText(vehicle);
      await expect(row).toContainText(`${date} (${slot})`);
      await expect(row.getByText("requested", { exact: true })).toBeVisible();
    }
    await verifyAppointment();
    await staff.getByRole("button", { name: "Leads", exact: true }).click();
    await expect(staff.getByText(customer, { exact: true })).toBeVisible();
    await expect(staff.getByText(/9000000000/).filter({ hasText: "Swift" })).toBeVisible();
    const stage = staff.getByLabel(`Change status for ${customer}`);
    await stage.selectOption("contacted");
    await expect(staff.getByText("Lead stage updated.")).toBeVisible();
    await staff.reload();
    await verifyAppointment();
  } finally {
    await staff.close();
  }
});
