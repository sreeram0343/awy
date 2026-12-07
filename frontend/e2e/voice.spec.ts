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
