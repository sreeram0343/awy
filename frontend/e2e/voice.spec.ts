import { expect, test } from "@playwright/test";

test("a muted Malayalam voice-agent turn returns its answer in the assistant", async ({ page }) => {
  await page.goto("/assistant");
  await page.getByRole("button", { name: "Mute Audio", exact: true }).click();
  await page.getByLabel("Conversation Language").selectOption("ml");
  const input = page.getByPlaceholder(/വാഹനങ്ങൾ/);
  await input.fill("15 ലക്ഷം രൂപയ്ക്ക് താഴെയുള്ള ഓട്ടോമാറ്റിക് SUV വേണം");
  const [response] = await Promise.all([
    page.waitForResponse("**/api/v1/voice/text"),
    input.press("Enter"),
  ]);
  expect(response.ok()).toBeTruthy();
  expect(response.request().postDataJSON()).toMatchObject({ language: "ml", synthesize_audio: false });
  const { data } = await response.json();
  expect(data.provider_status).toBe("muted");
  expect(data.audio_base64).toBeNull();
  expect(data.response_text).toMatch(/[\u0d00-\u0d7f]/);
  await expect(page.getByText(data.response_text, { exact: true })).toBeVisible();
});

test("purchase planning remembers the budget after reload and never loads inventory", async ({ page }) => {
  const inventory: string[] = [];
  page.on("request", request => {
    if (request.url().includes("/api/v1/vehicles")) inventory.push(request.url());
  });
  await page.goto("/assistant");
  for (const [text, expected] of [
    ["SUV", "on-road budget"],
    ["15 lakh", "fuel"],
    ["petrol automatic", "use it"],
    ["city", "pay in full"],
    ["EMI", "upfront"],
    ["3 lakh", "monthly EMI"],
    ["25000", "years or months"],
    ["5 years", "₹25,202.23"],
  ]) {
    if (text === "petrol automatic") await page.reload();
    const mute = page.getByRole("button", { name: "Mute Audio", exact: true });
    if (await mute.isVisible()) await mute.click();
    const input = page.getByPlaceholder(/Tell me about your travel/);
    await input.fill(text);
    const [response] = await Promise.all([page.waitForResponse("**/api/v1/voice/text"), input.press("Enter")]);
    expect(response.ok()).toBeTruthy();
    const { data } = await response.json();
    expect(data.response_text).toContain(expected);
    expect(data).not.toHaveProperty("recommended_vehicles");
    await expect(page.getByText(data.response_text, { exact: true })).toBeVisible();
  }
  expect(inventory).toEqual([]);
});

test("a spoken answer continues the same plan as typed answers", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "mediaDevices", { value: undefined });
    Object.defineProperty(window, "SpeechRecognition", {
      value: class {
        onstart!: () => void;
        onresult!: (event: unknown) => void;
        onend!: () => void;
        start() {
          this.onstart();
          this.onresult({ results: [{ isFinal: true, 0: { transcript: "petrol automatic" } }] });
          this.onend();
        }
        abort() {}
      },
    });
  });
  await page.goto("/assistant");
  await page.getByRole("button", { name: "Mute Audio", exact: true }).click();
  const input = page.getByPlaceholder(/Tell me about your travel/);
  await input.fill("A sedan under 12 lakh");
  await input.press("Enter");
  await expect(page.getByText(/Which fuel/)).toBeVisible();
  await page.getByLabel("Speak to AWY").click();
  await expect(page.getByText(/How would you use it/)).toBeVisible();
  await expect(page.getByText("petrol automatic", { exact: true })).toHaveCount(1);
});
