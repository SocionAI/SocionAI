import { expect, type Page } from "@playwright/test";

/** Complete the application's real verification challenge in disposable DEV tests. */
export async function completePortalCaptcha(page: Page): Promise<void> {
  const input = page.getByRole("textbox", { name: /CAPTCHA verification code/i });
  if ((await input.count()) === 0) return;
  const controls = input.locator("..");
  if (await controls.getByRole("button", { name: /^(?:Verified|CAPTCHA verified)/i }).isVisible()) return;
  await expect(input).toBeEnabled();
  const image = page.getByRole("img", { name: /^(?:CAPTCHA verification image|Security verification characters)/i });
  await expect(image).toBeVisible();
  const src = await image.getAttribute("src");
  const prefix = "data:image/svg+xml;charset=utf-8,";
  if (!src?.startsWith(prefix)) throw new Error("Unexpected DEV CAPTCHA image format.");
  const svg = decodeURIComponent(src.slice(prefix.length));
  const characters = [...svg.matchAll(/<text\b[^>]*>([A-Za-z2-9])<\/text>/g)]
    .map((match) => match[1]).join("");
  if (characters.length !== 6) throw new Error("Unexpected DEV CAPTCHA challenge format.");
  await input.fill(characters);
  await controls.getByRole("button", { name: /^(?:Verify|Verify CAPTCHA)$/i }).click();
  await expect(controls.getByRole("button", { name: /^(?:Verified|CAPTCHA verified)/i })).toBeVisible();
}
