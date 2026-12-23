import { expectSaved, typeAtEnd, waitForEditor } from "./support/editor";
import { expect, test, uniqueSlug } from "./support/fixtures";

/** A connection that drops, and the editor on a phone. */

/** A failed request always ends up in the browser console; these tests cause them on purpose. */
const offlineTest = test.extend({
  // eslint-disable-next-line no-empty-pattern
  consoleGuard: async ({}, use) => use(),
});

offlineTest(
  "without a connection, another page keeps the app and says why",
  async ({ page, context }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await context.setOffline(true);
    await page.getByRole("navigation").getByRole("link", { name: "Hosts" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Geen verbinding" })).toBeVisible();
    await context.setOffline(false);
    await page.getByRole("button", { name: "Herladen" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Hosts" })).toBeVisible();
  },
);

offlineTest("a save whose answer got lost is no conflict", async ({ page, api }) => {
  const slug = uniqueSlug("lost");
  const theme = await api.createTheme({ name: `E2E ${slug}`, slug, css: "/* basis */\n" });
  let saves = 0;
  await page.route("**/api/v1/themes/*/draft", async (route) => {
    if (route.request().method() !== "PUT" || saves++ > 0) return route.fallback();
    await route.fetch();
    await route.abort("connectionreset");
  });
  await page.goto(`/editor/${theme.id}`);
  await waitForEditor(page);
  await typeAtEnd(page, ".mine { color: #abcdef; }");
  await expect.poll(() => saves, { timeout: 15_000 }).toBeGreaterThan(1);
  await expectSaved(page);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  expect((await api.draft(theme.id)).css).toContain(".mine");
});

test.describe("phone (390 × 844)", () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });

  test("the preview has room for the page below its buttons", async ({ page, api }) => {
    const slug = uniqueSlug("phone");
    const theme = await api.createTheme({ name: `E2E ${slug}`, slug, css: "/* basis */\n" });
    await page.goto(`/editor/${theme.id}`);
    await waitForEditor(page);
    const frame = page.locator("iframe[data-ready=true]");
    await frame.scrollIntoViewIfNeeded();
    const visible = await frame.evaluate((element) => {
      const scroller = element.closest(".overflow-auto")!.getBoundingClientRect();
      return scroller.height;
    });
    expect(visible).toBeGreaterThan(150);
  });
});
