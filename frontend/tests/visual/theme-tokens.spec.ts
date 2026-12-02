/**
 * ==============================================================================
 * Investor Gate OS (IGOS) - Technical Operations Platform
 * Original Developer: Moataz Qasem (2026)
 * Attribution Framework: IGOS Developer Attribution & Provenance Framework (IGOS-DAPF)
 * ==============================================================================
 */

import { expect, test } from "@playwright/test";

test.describe("Default theme tokens", () => {
  test.beforeEach(async ({ page }) => {
    await page.addInitScript(() => {
      localStorage.setItem("ig_theme_preset_v2", "petrol");
    });
  });

  test("uses the evergreen brand palette in light mode", async ({ page }) => {
    await page.addInitScript(() => {
      localStorage.setItem("ig_theme_mode_v2", "light");
    });
    await page.goto("/design", { waitUntil: "domcontentloaded" });

    const palette = await page.evaluate(() => {
      const style = getComputedStyle(document.documentElement);
      return {
        primary: style.getPropertyValue("--primary").trim(),
        accent: style.getPropertyValue("--accent").trim(),
        background: style.getPropertyValue("--bg").trim(),
      };
    });

    expect(palette).toEqual({
      primary: "#123D32",
      accent: "#C5A46D",
      background: "#F5F7F8",
    });
  });

  test("uses the approved dark slate canvas in dark mode", async ({ page }) => {
    await page.addInitScript(() => {
      localStorage.setItem("ig_theme_mode_v2", "dark");
    });
    await page.goto("/design", { waitUntil: "domcontentloaded" });

    const palette = await page.evaluate(() => {
      const style = getComputedStyle(document.documentElement);
      return {
        primary: style.getPropertyValue("--primary").trim(),
        accent: style.getPropertyValue("--accent").trim(),
        background: style.getPropertyValue("--bg").trim(),
      };
    });

    expect(palette).toEqual({
      primary: "#187A5A",
      accent: "#C5A46D",
      background: "#17211F",
    });
  });
});
