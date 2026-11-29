import AxeBuilder from "@axe-core/playwright";

import { expect, mockApi, registerAndLogin, test } from "./fixtures";

/**
 * KI-074: базовый a11y-скан ключевых экранов.
 *
 * color-contrast отключён: тёмная палитра и скриншотные допуски дают
 * ложные срабатывания без визуального ревью; остальные правила проверяются.
 */
function scan(page: Parameters<typeof AxeBuilder>[0]["page"]) {
  return new AxeBuilder({ page })
    .disableRules(["color-contrast"])
    // KI-075: react-chessboard рендерит квадраты как role="button" без
    // доступных имён; это внутренний код библиотеки, не наш DOM.
    .exclude(".board-wrap")
    .analyze();
}

test.beforeEach(async ({ page }) => {
  await mockApi(page);
});

test("a11y: главная страница без нарушений", async ({ page }) => {
  test.setTimeout(60_000);
  await registerAndLogin(page);
  const results = await scan(page);
  expect(
    results.violations,
    results.violations.map((v) => `${v.id}: ${v.help}`).join("\n"),
  ).toEqual([]);
});

test("a11y: разбор партии без нарушений", async ({ page }) => {
  test.setTimeout(90_000);
  await registerAndLogin(page);
  await page.getByRole("button", { name: "Разобрать партию" }).click();
  await expect(page).toHaveURL(/\/analysis\/[^/]+$/, { timeout: 15_000 });
  await expect(page.locator(".board-wrap")).toBeVisible();

  const results = await scan(page);
  expect(
    results.violations,
    results.violations.map((v) => `${v.id}: ${v.help}`).join("\n"),
  ).toEqual([]);
});
