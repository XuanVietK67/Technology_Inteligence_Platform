import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { DETAIL_ID } from "./fixtures";

const AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

const PAGES = [
  {
    name: "home",
    path: "/",
    h1: "Technology Intelligence Platform",
    ready: { role: "link", name: "Browse documents" },
  },
  {
    name: "documents",
    path: "/documents",
    h1: "Documents",
    ready: { role: "navigation", name: "Pagination" },
  },
  {
    name: "document",
    path: `/documents/${DETAIL_ID}`,
    h1: /.+/,
    ready: { role: "heading", name: "Sources" },
  },
  {
    name: "trending",
    path: "/trending",
    h1: "Trending",
    ready: { role: "navigation", name: "Pagination" },
  },
] as const;

for (const p of PAGES) {
  test.describe(`${p.name} page`, () => {
    test.beforeEach(async ({ page }) => {
      await page.goto(p.path);
      await expect(
        page.getByRole(p.ready.role, { name: p.ready.name }).first(),
      ).toBeVisible();
    });

    test("has exactly one h1 and lang en", async ({ page }) => {
      const h1 = page.getByRole("heading", { level: 1 });
      await expect(h1).toHaveCount(1);
      await expect(h1).toHaveText(p.h1);
      await expect(page.locator("html")).toHaveAttribute("lang", "en");
    });

    test("has no axe violations", async ({ page }) => {
      const results = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze();
      expect(results.violations).toEqual([]);
    });

    test("has no horizontal scroll at page level", async ({ page }) => {
      const overflow = await page.evaluate(() => {
        const el = document.documentElement;
        return el.scrollWidth - el.clientWidth;
      });
      expect(overflow).toBeLessThanOrEqual(0);
    });

    test("screenshot", async ({ page }, testInfo) => {
      await page.screenshot({
        path: `e2e/screenshots/${testInfo.project.name}/${p.name}.png`,
        fullPage: true,
      });
    });
  });
}

test("filtering by source GitHub puts source=github in the URL", async ({
  page,
}) => {
  await page.goto("/documents");
  await page.getByLabel("Source").selectOption({ label: "GitHub" });
  await page.getByRole("button", { name: "Search", exact: true }).click();

  await expect(page).toHaveURL(/source=github/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "Documents",
  );
});

test("Next goes to page 2 of 3", async ({ page }) => {
  await page.goto("/documents");
  await page.getByRole("link", { name: "Next", exact: true }).click();

  await expect(page).toHaveURL(/page=2/);
  await expect(page.getByText("Page 2 of 3")).toBeVisible();
});

test("Details on the documents list opens the detail page", async ({ page }) => {
  await page.goto("/documents");
  await page.getByRole("link", { name: "Details", exact: true }).first().click();

  await expect(page).toHaveURL(/\/documents\/\d+$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
});

test("Details on trending opens the detail page", async ({ page }) => {
  await page.goto("/trending");
  await page.getByRole("link", { name: "Details", exact: true }).first().click();

  await expect(page).toHaveURL(/\/documents\/\d+$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
});

test("the detail page links to its sources", async ({ page }) => {
  await page.goto(`/documents/${DETAIL_ID}`);

  await expect(
    page.getByRole("heading", { level: 2, name: "Sources" }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: "Hacker News", exact: true })).toHaveAttribute(
    "href",
    "https://news.ycombinator.com/item?id=4242",
  );
});

test("on mobile the menu button opens the navigation sheet", async ({
  page,
}, testInfo) => {
  test.skip(testInfo.project.name !== "mobile", "mobile only");

  await page.goto("/");
  await page.getByRole("button", { name: /menu/i }).click();

  await expect(
    page.getByRole("dialog").getByRole("link", { name: "Documents", exact: true }),
  ).toBeVisible();
});
