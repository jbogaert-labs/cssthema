import { expect, test } from "@playwright/test";

/**
 * An SVG from a fetched or uploaded site can contain script. LookForge only shows it as an image
 * (`<img>` or a CSS background, see backend `page_upload`) and serves stored files with a
 * Content-Security-Policy that blocks script (`/api/v1/assets/{id}`). Neither way runs it.
 */
const EVIL_SVG =
  '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" onload="top.__svgRan=1">' +
  "<script>top.__svgRan=1</script><rect width='40' height='40' fill='red'/></svg>";
const DATA_URL = `data:image/svg+xml;base64,${Buffer.from(EVIL_SVG).toString("base64")}`;
// The headers of the asset endpoint (backend/src/cssthema/api/v1/services.py).
const ASSET_HEADERS = {
  "Content-Type": "image/svg+xml",
  "X-Content-Type-Options": "nosniff",
  "Content-Security-Policy": "default-src 'none'; sandbox",
};

test("an SVG with script shows as an image and its script does not run", async ({ page }) => {
  await page.setContent(
    `<img id="img" src="${DATA_URL}" alt="">` +
      `<div id="bg" style="width:40px;height:40px;background:url('${DATA_URL}')"></div>`,
  );
  const img = page.locator("#img");
  await expect.poll(() => img.evaluate((el: HTMLImageElement) => el.naturalWidth)).toBe(40);
  await page.waitForTimeout(300);
  expect(await page.evaluate(() => (window as { __svgRan?: number }).__svgRan)).toBeUndefined();
});

test("an SVG served by LookForge runs no script when opened directly", async ({ page }) => {
  const errors: string[] = [];
  page.on("console", (message) => errors.push(message.text()));
  await page.route("https://lookforge.test/**", (route) =>
    route.fulfill({ status: 200, headers: ASSET_HEADERS, body: EVIL_SVG }),
  );
  await page.goto("https://lookforge.test/api/v1/assets/evil");
  await page.waitForTimeout(300);
  // Still drawn as an image ...
  await expect(page.locator("rect")).toHaveCount(1);
  // ... but neither the <script> nor onload ran.
  expect(await page.evaluate(() => (window as { __svgRan?: number }).__svgRan)).toBeUndefined();
});
