const { chromium } = require("../node_modules/playwright");
const assert = require("node:assert/strict");
const { AxeBuilder } = require("../node_modules/@axe-core/playwright");
const base = process.env.TEST_URL || "http://127.0.0.1:8190";
(async () => {
  const browser = await chromium.launch({ args: ["--no-sandbox"] });
  try {
    async function review(p, name) {
      for (const width of [320, 390, 768, 1440]) {
        await p.setViewportSize({ width, height: 880 });
        if (await p.evaluate(() => document.documentElement.scrollWidth > innerWidth)) {
          process.exitCode = 1;
          console.log(
            name,
            width,
            await p.evaluate(() =>
              Array.from(document.querySelectorAll("*"))
                .filter((e) => e.getBoundingClientRect().right > innerWidth)
                .map((e) => e.tagName + ":" + String(e.className).slice(0, 18))
                .slice(0, 10)
            )
          );
        }
        if ([390, 1440].includes(width))
          await p.screenshot({ path: "/tmp/new" + name + width + ".png" });
      }
      const violations = (await new AxeBuilder({ page: p }).analyze()).violations;
      console.log(
        name,
        violations.map((x) => [x.id, x.nodes[0].target])
      );
      if (violations.length) process.exitCode = 1;
    }
    async function actor(name) {
      const p = await (await browser.newContext()).newPage();
      p.on("pageerror", (e) => {
        process.exitCode = 1;
        console.error("PAGE", e.message);
      });
      p.setDefaultTimeout(16000);
      await p.goto(base + "/login/?demo=true");
      if (await p.getByText("Continue", { exact: true }).isVisible())
        await p.getByText("Continue", { exact: true }).click();
      await p.waitForSelector("[data-actor]");
      if (name === "admin") await review(p, "Login");
      await p.click('[data-actor="' + name + '"]');
      await p.click("form button[type=submit]");
      await p.waitForURL(/donations|admin-panel/);
      await p.getByRole("tab").first().waitFor();
      return p;
    }
    const [a, p, n, d] = await Promise.all(["admin", "ngo2", "ngo1", "donor1"].map(actor));
    await review(a, "Admin");
    await review(n, "NGO");
    await review(d, "Donor");
    await a.getByText("Approve", { exact: true }).first().click();
    await p.getByLabel("Open FoodConnect assistant").waitFor();
    await n.getByLabel("Open FoodConnect assistant").click();
    await n.getByText("Find a pickup").click();
    await n.locator(".messenger .result").first().waitFor();
    await n.getByLabel("Close assistant").click();
    await d.getByText("Post donation").click();
    await d.fill("[name=title]", "Preview pasta");
    await d.fill("[name=qty]", "24 servings");
    await d.getByText("Continue").click();
    await d.fill(
      "[type=datetime-local]",
      new Date(Date.now() + 7200000).toISOString().slice(0, 16)
    );
    await d.getByText("Continue").click();
    await d.locator("form button[type=submit]").click();
    await d.getByText("Thank you!").waitFor();
    await d.getByText("Track donation").click();
    await n.locator("article").filter({ hasText: "Preview pasta" }).getByText("Claim food").click();
    await n
      .locator("article")
      .filter({ hasText: "Preview pasta" })
      .getByText("Collected", { exact: true })
      .click();
    await n.getByText("Yes", { exact: true }).click();
    await d.getByRole("tab", { name: /History/ }).click();
    await d.getByText("Preview pasta").waitFor();
    await d.getByText("Impact", { exact: true }).click();
    await d.getByText("Community impact").waitFor();
    await review(d, "Impact");
    a.once("dialog", (dlg) => dlg.accept());
    await a.getByText("Reset demo").click();
    await a.waitForSelector("[data-actor]");
    console.log("Four interactive sessions passed");
  } finally {
    await browser.close();
  }
})();
