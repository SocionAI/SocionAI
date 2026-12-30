import { expect, test } from "@playwright/test";
import { completePortalCaptcha } from "./portal-captcha";

test("submits the displayed DEV challenge through the verification control", async ({ page }) => {
  const svg = '<svg xmlns="http://www.w3.org/2000/svg">' +
    [..."aB2cD9"].map((ch) => `<text>${ch}</text>`).join("") + "</svg>";
  await page.setContent(`
    <img alt="CAPTCHA verification image" src="data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}" />
    <div><input aria-label="CAPTCHA verification code" />
    <button onclick="this.textContent='Verified'; this.previousElementSibling.disabled=true">Verify</button></div>
  `);
  await completePortalCaptcha(page);
  await expect(page.getByRole("textbox", { name: "CAPTCHA verification code" })).toHaveValue("aB2cD9");
});

test("rejects an unexpected challenge format", async ({ page }) => {
  await page.setContent(`
    <img alt="CAPTCHA verification image" src="data:image/svg+xml;charset=utf-8,${encodeURIComponent("<svg></svg>")}" />
    <div><input aria-label="CAPTCHA verification code" /><button>Verify</button></div>
  `);
  await expect(completePortalCaptcha(page)).rejects.toThrow("Unexpected DEV CAPTCHA challenge format.");
});
