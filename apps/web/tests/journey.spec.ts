import AxeBuilder from "@axe-core/playwright";
import { expect, test, type BrowserContext } from "@playwright/test";

const webOrigin = process.env.TEST_WEB_ORIGIN ?? "http://localhost:13000";
const apiOrigin = process.env.TEST_API_ORIGIN ?? "http://localhost:18000";

async function authenticatePreview(context: BrowserContext) {
  const modalToken = process.env.TEST_MODAL_CONNECT_TOKEN;
  if (modalToken) {
    if (new URL(webOrigin).protocol !== "https:" || apiOrigin !== `${webOrigin}/api`) {
      throw new Error("Modal browser tests require a single HTTPS origin");
    }
    await context.addCookies([{ name: "_modal_connect_token", value: modalToken, url: webOrigin, secure: true, httpOnly: true }]);
    return;
  }
  if (apiOrigin === `${webOrigin}/api` && webOrigin === "http://localhost:8080") return;
  const secret = process.env.VERCEL_AUTOMATION_BYPASS_SECRET;
  if (webOrigin === "http://localhost:13000") return;
  if (!/^https:\/\/[A-Za-z0-9.-]+$/.test(webOrigin) || !secret) throw new Error("Protected preview settings required");
  await context.route(`${webOrigin}/**`, async (route) => {
    const response = await route.fetch({
      headers: { ...route.request().headers(), "x-vercel-protection-bypass": secret },
      maxRedirects: 0,
    });
    if (response.status() >= 300 && response.status() < 400 && response.status() !== 304) {
      await response.dispose();
      await route.abort();
      return;
    }
    await route.fulfill({ response });
    await response.dispose();
  });
}

test.beforeEach(async ({ context }) => authenticatePreview(context));

test("example and privacy remain available without scripts or an API", async ({ browser }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, viewport: { width: 320, height: 720 } });
  await authenticatePreview(context);
  await context.route(`${apiOrigin}/**`, (route) => route.abort());
  const page = await context.newPage();
  await page.goto("/example#receipt");
  await expect(page.getByRole("heading", { name: "Upload proof you graduated" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Choose one document you have" })).toBeHidden();
  await page.getByRole("link", { name: "Try using your final-year marks statement" }).click();
  await expect(page.getByText("You still can’t tell from the upload prompt", { exact: false })).toBeVisible();
  await page.getByRole("link", { name: "Try the fix" }).click();
  await expect(page.getByRole("heading", { name: "Choose one document you have" })).toBeVisible();
  await page.getByRole("link", { name: "Final-year statement of marks" }).click();
  await expect(page.getByText("Your final-year marks statement is enough for this step.", { exact: false })).toBeVisible();
  const source = page.getByRole("link", { name: "Read the University of Delhi guidelines, item 5 (PDF)" });
  await expect(source).toHaveAttribute("href", /^https:\/\/www\.du\.ac\.in\/.*\.pdf#page=1$/);
  await page.getByRole("link", { name: "Replay the original step" }).click();
  await expect(page.getByRole("heading", { name: "Upload proof you graduated" })).toBeVisible();
  await expect(page.getByText("You still can’t tell from the upload prompt", { exact: false })).toBeVisible();
  await expect(page.getByText("Your final-year marks statement is enough for this step.", { exact: false })).toBeHidden();
  expect(await page.locator("script").count()).toBe(0);
  const privacy = await page.goto("/privacy");
  await expect(page.getByRole("heading", { name: "Privacy choices" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Open your plan" })).toHaveAttribute("href", "/plan");
  expect(privacy?.headers()["content-security-policy"]).toContain("script-src 'none'");
  expect(await page.locator("script").count()).toBe(0);
  await context.close();
});

test("chat intake, follow-up, private plan, export and revocation", async ({ page, browser }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const destinations = new Set<string>();
  const leaked: string[] = [];
  page.on("request", (request) => {
    destinations.add(new URL(request.url()).origin);
    if ((request.url() + request.postData()).includes("private-canary-31")) leaked.push(request.method());
  });
  await page.goto("/");
  expect((await new AxeBuilder({ page }).withTags(["wcag2a","wcag2aa","wcag21a","wcag21aa"]).analyze()).violations).toEqual([]);
  await page.getByRole("textbox", { name: "Describe your situation" }).fill(
    "I studied at Synthetic Issuer and I am applying to Synthetic Destination. I completed all requirements. private-canary-31",
  );
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByText(/I studied at Synthetic Issuer/)).toBeVisible();
  for (const [label, text] of [["Degree-awarding institution", "Synthetic Issuer"], ["Destination institution", "Synthetic Destination"]]) {
    const field = page.getByRole("combobox", { name: label });
    await page.getByRole("button", { name: `Search for ${text}` }).click();
    await expect(page.getByRole("option", { name: new RegExp(text) })).toBeVisible();
    await field.press("ArrowDown");
    await field.press("Enter");
  }
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByLabel("Academic status")).toHaveValue("COMPLETION_CONFIRMED");
  await expect(page.getByLabel("Application stage")).toHaveValue("APPLICATION");
  await page.getByRole("button", { name: "Check document options" }).click();
  await page.getByLabel("Passphrase").fill(process.env.TEST_DEMO_PASSWORD!);
  await page.getByRole("button", { name: "Sign in and check" }).click();
  await expect(page.getByRole("heading", { name: /Request your completion letter/i })).toBeVisible();
  await page.goto("/plan");
  await expect(page.getByRole("heading", { name: /Request your completion letter/i })).toBeVisible();
  await expect(page.getByText(/private-canary-31/)).toHaveCount(0);
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export JSON" }).click();
  expect((await download).suggestedFilename()).toBe("credevia-plan.json");
  await page.getByRole("button", { name: "Share plan" }).click();
  await page.getByRole("button", { name: "Create link" }).click();
  const sharedUrl = await page.getByLabel("Public link").inputValue();
  const recipientContext = await browser.newContext();
  await authenticatePreview(recipientContext);
  const recipient = await recipientContext.newPage();
  await recipient.goto(sharedUrl);
  await expect(recipient.getByRole("heading", { name: /Request your completion letter/i })).toBeVisible();
  await expect(recipient.getByText("Academic status:", { exact: false })).toHaveCount(0);

  await page.getByRole("textbox", { name: "Ask a follow-up" }).fill("What do I do?");
  await page.getByRole("button", { name: "Send message" }).click();
  const reply = page.locator(".chat-turn").filter({ hasText: "Open the issuer’s instructions" }).filter({
    has: page.getByRole("link", { name: "Synthetic Issuer", exact: true }),
  });
  await expect(reply).toContainText("The registrar issues a completion letter.");

  await page.getByRole("textbox", { name: "Ask a follow-up" }).fill("What if I only have semester marksheets?");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByText(/no verified acceptance rule for semester marksheets/)).toBeVisible();

  await page.getByRole("textbox", { name: "Ask a follow-up" }).fill("What about after admission?");
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByLabel("Application stage")).toHaveValue("FINAL_DOCUMENTS");
  await page.getByRole("button", { name: "Check document options" }).click();
  await expect(page.getByRole("heading", { name: "Confirm which document your program requires" })).toBeVisible();
  await expect(page.getByText(/Final documents · Checked/)).toBeVisible();
  await page.route(`${apiOrigin}/v1/jobs/*`, async (route) => {
    if (route.request().method() === "DELETE") await route.abort();
    else await route.continue();
  });
  await page.getByRole("button", { name: "Clear my plan" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "Could not confirm deletion" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Confirm which document your program requires" })).toBeVisible();
  await page.unroute(`${apiOrigin}/v1/jobs/*`);
  await page.getByRole("button", { name: "Clear my plan" }).click();
  await expect(page.getByRole("status")).toContainText("Your plan was cleared");
  await recipient.reload();
  await expect(recipient.getByRole("heading", { name: "This shared plan is unavailable" })).toBeVisible();
  expect([...destinations].filter((host) => ![webOrigin, new URL(apiOrigin).origin].includes(host))).toEqual([]);
  expect(leaked).toEqual([]);
  await recipientContext.close();
});

test("the entry screen fits mobile and desktop widths", async ({ page }) => {
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 860 });
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "What are you trying to get done?" })).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
    expect(overflow, `layout at ${width}px`).toBe(false);
    const field = await page.getByRole("textbox", { name: "Describe your situation" }).boundingBox();
    expect(field && field.y + field.height <= 860, `composer at ${width}px`).toBe(true);
    if (width === 390) {
      await page.waitForLoadState("networkidle");
      const bytes = await page.evaluate(() => performance.getEntriesByType("resource")
        .filter((entry) => new URL(entry.name).pathname.endsWith(".js"))
        .reduce((total, entry) => total + (entry as PerformanceResourceTiming).encodedBodySize, 0));
      console.log(`Initial route compressed JS bytes: ${bytes}`);
      if (webOrigin === "http://localhost:13000") expect(bytes).toBeLessThanOrEqual(170 * 1024);
    }
  }
});

test("public-policy clarification carries both official sources into the plan", async ({ page }) => {
  test.skip(process.env.TEST_PROVIDER_CASES !== "1", "Requires the verified pilot database");
  await page.goto("/");
  await page.getByRole("button", { name: "Choose institutions" }).click();
  for (const [label, text, name] of [
    ["Degree-awarding institution", "Oxford University", "University of Oxford"],
    ["Destination institution", "ETH Zürich", "ETH Zurich"],
  ]) {
    const field = page.getByRole("combobox", { name: label });
    await field.fill(text);
    await expect(page.getByRole("option", { name: new RegExp(name) })).toBeVisible();
    await field.press("ArrowDown");
    await field.press("Enter");
  }
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel("Application stage").selectOption("APPLICATION");
  await page.getByLabel("Academic status").selectOption("COMPLETION_CONFIRMED");
  await page.getByRole("button", { name: "Check document options" }).click();
  await page.getByLabel("Passphrase").fill(process.env.TEST_DEMO_PASSWORD!);
  await page.getByRole("button", { name: "Sign in and check" }).click();
  await expect(page.getByRole("heading", { name: "Was your previous degree a bachelor’s?" })).toBeVisible();
  await page.getByRole("button", { name: "Yes, a bachelor’s" }).click();
  await expect(page.getByRole("heading", { name: "Check the requirements for your document" })).toBeVisible();
  await expect(page.locator("section").filter({ has: page.getByRole("heading", { name: "Requirements" }) })
    .getByText(/Include the official final transcript/)).toBeVisible();
  await page.getByText("Sources (4)").click();
  await expect(page.getByRole("link", { name: "University of Oxford" })).toHaveAttribute("href", /^https:\/\/www\.ox\.ac\.uk\//);
  await expect(page.getByRole("link", { name: "ETH Zurich" })).toHaveCount(3);
  await page.getByRole("button", { name: "Clear my plan" }).click();
  await expect(page.getByRole("status")).toContainText("Your plan was cleared");
});

test("shared evidence renders as text and blocks unsafe navigation", async ({ page }) => {
  const id = "T".repeat(43);
  const content = '<img src="https://unexpected.invalid/mark" onerror="alert(1)">';
  await page.route(`${apiOrigin}/v1/plans/${id}`, (route) => route.fulfill({
    headers: { "Access-Control-Allow-Origin": webOrigin },
    json: {
      schemaVersion: 1, outcome: "ASK_ADMISSIONS",
      context: { sourceName: "Issuer", destinationName: "Recipient", stage: "APPLICATION" },
      primaryAction: { kind: "CONTACT_ADMISSIONS", url: "javascript:alert(1)" },
      materialConditions: [], steps: [], evidence: [], scopeSummary: content,
      checkedAt: "2026-12-08T00:00:00Z", engineVersion: "2.0",
    },
  }));
  await page.goto(`/p/${id}`);
  await expect(page.getByText(content, { exact: true })).toBeVisible();
  await expect(page.locator('img[src*="unexpected.invalid"], a[href^="javascript:"]')).toHaveCount(0);
});
