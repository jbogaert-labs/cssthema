import { waitForEditor } from "./support/editor";
import { expect, test, uniqueSlug } from "./support/fixtures";

/** Het kleurpaneel: live aanpassen, terug naar het origineel en bewaren als variant. */
test("kleurpaneel past live aan en bewaart een variant", async ({ page, api }) => {
  const slug = uniqueSlug("kleurpaneel");
  const name = `E2E kleurpaneel ${slug.slice(-6)}`;
  const css = ":root { --accent: #ff0000; }\n.x { color: #ff0000; background: #000000; }\n";
  const theme = await api.createTheme({ name, slug, css });
  await page.goto(`/editor/${theme.id}`);
  await waitForEditor(page);

  await page.locator(".monaco-editor .view-lines").click();
  await page.keyboard.press("Control+k");
  await page.keyboard.type("kleurpaneel");
  await page.keyboard.press("Enter");
  const panel = page.getByRole("dialog", { name: "Kleurpaneel" });
  await expect(panel.getByTestId("color-#ff0000")).toContainText("--accent");

  const red = panel.getByLabel("Waarde van #ff0000 (hex, rgb of hsl)");
  await red.fill("#00ff00");
  await red.press("Enter");
  await expect.poll(async () => (await api.draft(theme.id)).css).toContain("--accent: #00ff00");

  await panel.getByTestId("colors-reset").click();
  await expect.poll(async () => (await api.draft(theme.id)).css).toBe(css);

  await red.fill("#0000ff");
  await red.press("Enter");
  await panel.getByTestId("colors-variant-name").fill(`${name} blauw`);
  await panel.getByTestId("colors-save-variant").click();
  await expect(panel).toBeHidden();
  await expect(page.getByText(`Variant ${name} blauw gemaakt`)).toBeVisible();
  await expect.poll(async () => (await api.draft(theme.id)).css).toBe(css);

  const found = await page.request.get("/api/v1/themes", { params: { q: `${name} blauw` } });
  const variant = ((await found.json()) as { items: { id: string; name: string }[] }).items.find(
    (item) => item.name === `${name} blauw`,
  );
  expect(variant).toBeDefined();
  api.track(variant!.id);
  expect((await api.draft(variant!.id)).css).toContain("--accent: #0000ff");
});
