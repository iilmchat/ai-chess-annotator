import { expect, mockApi, REAL_BACKEND, registerAndLogin, test } from "./fixtures";

/**
 * T-140: real-backend сценарий чата (в mocked-режиме не запускается —
 * для него есть chat-context.spec.ts с page.route).
 */
test.beforeEach(async ({ page }) => {
  await mockApi(page);
});

test("чат: ответ по разобранной партии (real backend)", async ({ page }) => {
  test.skip(!REAL_BACKEND, "только real-backend job");
  test.setTimeout(240_000);

  await registerAndLogin(page);
  await page.getByRole("button", { name: "Разобрать партию" }).click();
  await expect(page).toHaveURL(/\/analysis\/[^/]+$/, { timeout: 150_000 });

  await page.getByTestId("chat-message-input").fill("Оцени позицию.");
  await page.getByRole("button", { name: "Спросить" }).click();

  const answer = page.locator(".chat__message--assistant").last();
  await expect(answer).toBeVisible({ timeout: 120_000 });
  await expect(answer).not.toBeEmpty();
});
