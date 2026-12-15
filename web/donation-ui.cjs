const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const base = process.env.TEST_URL || "http://127.0.0.1:8190";
(async () => {
  const browser = await chromium.launch({ args: ["--no-sandbox"] });
  try {
    for (const width of [320, 390, 1440]) {
      const reduced = width === 320;
      const page = await browser.newPage({
        viewport: { width, height: 844 },
        reducedMotion: reduced ? "reduce" : "no-preference",
      });
      page.setDefaultTimeout(12000);
      const errors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      await page.goto(base + "/login/?demo=true");
      await page.click("[data-actor=donor1]");
      await page.click("form [type=submit]");
      await page.locator(".dashboard-search svg").waitFor();
      await page.click(".orb");
      const prompt = page.locator(".composer textarea");
      await prompt.focus();
      assert.deepEqual(
        await prompt.evaluate((e) => [
          getComputedStyle(e, "::placeholder").textDecorationLine,
          getComputedStyle(e).borderTopWidth,
          getComputedStyle(e).outlineStyle,
        ]),
        ["none", "0px", "none"]
      );
      await page.getByLabel("Close assistant").click();
      await page.getByText("Post donation", { exact: true }).click();
      const next = () => page.click("form button[type=submit]");
      const fits = async () =>
        assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      const shot = async (name) => {
        await page.waitForTimeout(350);
        await fits();
        if (process.env.SHOTS) await page.screenshot({ path: "/tmp/" + name + width + ".png" });
      };
      await shot("food");
      await page.fill("[name=title]", "Pasta");
      await page.fill("[name=qty]", "-1");
      await next();
      await page.getByRole("alert").waitFor();
      await page.fill("[name=qty]", "19 servings");
      await page.getByLabel("Increase quantity").click();
      assert.equal(await page.inputValue("[name=qty]"), "20 servings");
      // Measure the painted panels, including the old one on the way out.
      // Counting calls to animate() missed single-frame layout jumps.
      const slide = async (selector, destination) => {
        const samples = await page.evaluate(
          async ({ selector, destination }) => {
            const card = document.querySelector(".donation");
            const stages = card.querySelectorAll(".stage");
            const incoming = stages[destination];
            const outgoing = card.querySelector(".stage[aria-current=step]");
            const frames = [];
            const start = performance.now();
            card.querySelector(selector).click();
            do {
              await new Promise(requestAnimationFrame);
              frames.push({
                height: card.getBoundingClientRect().height,
                enter: Number(getComputedStyle(incoming).opacity),
                leave: Number(getComputedStyle(outgoing).opacity),
                left: incoming.getBoundingClientRect().left,
              });
            } while (performance.now() - start < 430);
            return frames;
          },
          { selector, destination }
        );
        const heights = samples.map((f) => f.height);
        assert(Math.max(...heights) - Math.min(...heights) < 2, "Card jumped during step change");
        assert.equal(samples.at(-1).enter, 1);
        assert.equal(samples.at(-1).leave, 0);
        for (const phase of ["enter", "leave"]) {
          assert.equal(
            samples.some((f) => f[phase] > 0 && f[phase] < 1),
            !reduced,
            phase
          );
        }
        const positions = new Set(samples.map((f) => Math.round(f.left))).size;
        assert(reduced ? positions === 1 : positions > 2);
        return positions;
      };
      const transitions = [await slide("button[type=submit]", 1)];
      await page.click(".choices button:nth-child(2)");
      await shot("time");
      transitions.push(await slide("button[type=submit]", 2));
      await shot("review");
      transitions.push(await slide(".recap button", 0));
      assert.equal(await page.inputValue("[name=qty]"), "20 servings");
      assert.deepEqual(errors, []);
      console.log(
        width,
        "px, prompt focus, search, validation, edit and motion passed. Distinct frame positions",
        transitions
      );
      await page.close();
    }
  } finally {
    await browser.close();
  }
})();
