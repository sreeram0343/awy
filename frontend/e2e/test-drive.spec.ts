import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

test("a customer can price a Swift and request a test drive visible to dealership staff", async ({ page, browser }) => {
  const credential = process.env.AWY_E2E_STAFF_TOKEN;
  if (!credential) throw new Error("Issue an AWY_E2E_STAFF_TOKEN for the disposable dealership first.");

  const customer = `Browser Test ${randomUUID()}`;
  const date = new Date(Date.now() + 7 * 86400_000).toISOString().slice(0, 10);
  const slot = "11:30 AM";

  await page.goto("/");
  await page.getByRole("banner").getByRole("link", { name: "Explore Vehicles" }).click();

  async function findSwift() {
    const loaded = page.waitForResponse(response => {
      const url = new URL(response.url());
      return url.pathname === "/api/v1/vehicles" && url.searchParams.get("query") === "Swift";
    });
    await page.getByPlaceholder(/Search by make/).fill("Swift");
    const response = await loaded;
    expect(response.ok()).toBeTruthy();
    const { data } = await response.json();
    expect(data).toHaveLength(1);
    expect(data[0].model).toBe("Swift");
    await expect(page.getByRole("heading", { name: "Swift", exact: true })).toBeVisible();
    return data[0];
  }

  const vehicle = await findSwift();
  await page.getByRole("button", { name: "View Specs" }).click();
  const [price, emi] = await Promise.all([
    page.waitForResponse("**/calculate/on-road-price"),
    page.waitForResponse("**/calculate/emi"),
    page.getByRole("button", { name: "Calculate EMI" }).click(),
  ]);
  expect(price.ok()).toBeTruthy();
  expect(emi.ok()).toBeTruthy();
  expect(price.request().postDataJSON().ex_showroom_price).toBe(vehicle.ex_showroom_price);
  const onRoad = (await price.json()).data.total_on_road_price;
  const monthly = (await emi.json()).data.monthly_emi;
  expect(onRoad).toBeGreaterThan(vehicle.ex_showroom_price);
  expect(monthly).toBeGreaterThan(0);
  expect(emi.request().postDataJSON().total_price).toBe(onRoad);
  await expect(page.getByText(/Estimated On-Road Price \(KL\)/).locator("..")).toContainText(`₹${onRoad.toLocaleString("en-IN")}`);
  await expect(page.getByText("Monthly Installment", { exact: true }).locator("..")).toContainText(`₹${monthly.toLocaleString("en-IN")}`);

  await page.goto("/assistant?tab=vehicles");
  await findSwift();
  await page.getByRole("button", { name: "Test Drive", exact: true }).click();
  await page.getByPlaceholder("Enter your full name").fill(customer);
  await page.getByPlaceholder("+91 98470 00000").fill("9000000000");
  await page.locator('input[type="date"]').fill(date);
  await page.locator("select").filter({ has: page.getByRole("option", { name: slot }) }).selectOption(slot);
  const submit = page.getByRole("button", { name: "Submit Request" });
  await expect(submit).toBeDisabled();
  await page.getByLabel(/I provide consent/).check();
  await page.getByLabel(/I also consent to a sales follow-up/).check();
  const [booking] = await Promise.all([
    page.waitForResponse("**/leads/appointments/request"),
    submit.click(),
  ]);
  expect(booking.ok()).toBeTruthy();
  expect(booking.request().postDataJSON().variant_id).toBe(vehicle.id);
  expect((await booking.json()).data.status).toBe("requested");
  await expect(page.getByRole("heading", { name: "Test Drive Request Submitted (requested)" })).toBeVisible();
  await expect(page.getByText(/Your request for/)).toContainText(`${date} (${slot})`);

  const staff = await browser.newPage();
  try {
    await staff.goto("http://127.0.0.1:3000/staff");
    await expect(staff.getByRole("button", { name: "Appointments", exact: true })).toHaveCount(0);
    await staff.getByPlaceholder("Enter staff bearer token").fill(credential);
    await staff.getByRole("button", { name: "Sign In to Staff Portal" }).click();
    async function verifyAppointment() {
      await staff.getByRole("button", { name: "Appointments", exact: true }).click();
      const row = staff.getByRole("group", { name: `Test drive for ${customer}`, exact: true });
      await expect(row).toContainText(`${vehicle.make} Swift ${vehicle.variant}`);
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
