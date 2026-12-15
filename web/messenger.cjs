const { chromium } = require("playwright"),
  assert = require("node:assert/strict");
const base = process.env.TEST_URL || "http://localhost:8188";
(async () => {
  const b = await chromium.launch({ args: ["--no-sandbox"] });
  try {
    for (const actor of ["donor1", "ngo1"]) {
      const p = await b.newPage({ viewport: { width: 390, height: 844 } });
      p.setDefaultTimeout(7000);
      p.on("pageerror", (e) => console.log(e.message));
      let logout = false;
      p.on("request", (r) => {
        if (r.url().endsWith("/logout")) logout = true;
      });
      await p.goto(base + "/login/?demo=true");
      if (await p.getByText("Continue", { exact: true }).isVisible())
        await p.getByText("Continue", { exact: true }).click();
      await p.click("[data-actor=" + actor + "]");
      await p.click("form [type=submit]");
      await p.click(".orb");
      const d = p.locator(".messenger");
      const click = (label) => d.getByRole("button", { name: label, exact: true }).last().click();
      assert.equal((await d.boundingBox()).width, 390);
      if (actor === "donor1") {
        const year = new Date().getFullYear() + 1;
        await p.fill(".composer textarea", "Donate 55 packs of maggie near expiry in  Jan " + year);
        await p.press(".composer textarea", "Enter");
        const day = d.locator(".parts select");
        await day.waitFor({ timeout: 25000 });
        assert.match(await d.locator(".month-heading").innerText(), new RegExp("January " + year));
        assert.equal(await d.locator(".choices").count(), 0);
        assert.match(await d.locator(".donation-details").innerText(), /maggie · 55 packs/i);
        const review = d.getByRole("button", { name: "Review donation" });
        assert(await review.isDisabled());
        assert.equal(await day.inputValue(), "");
        await day.selectOption("15");
        assert(await review.isDisabled());
        await d.locator("input[type=time]").fill("17:45");
        await click("Review donation");
        await click("Edit");
        assert.equal(
          await d.locator("input[type=datetime-local]").inputValue(),
          year + "-01-15T17:45"
        );
        await click("Review donation");
        await click("No");
        await d.getByText("Cancelled. Nothing changed.").waitFor();
        console.log("Pack quantity and month-only expiry passed");
        await p.fill(".composer textarea", "20 servings of pasta");
        await p.press(".composer textarea", "Enter");
        await p.fill(
          "[type=datetime-local]",
          new Date(Date.now() + 3600000).toISOString().slice(0, 16),
          { timeout: 25000 }
        );
        await click("Review donation");
        await d.getByRole("button", { name: "Yes" }).waitFor();
        await p.screenshot({ path: "/tmp/donor-review.png", animations: "disabled" });
        await click("Edit");
        await click("Review donation");
        await click("Yes");
        await d.getByText("Donation published.").waitFor();
      } else {
        await click("Find a pickup");
        await click("Claim");
        await click("No");
        await click("Claim");
        await click("Yes");
        await d.getByText("Pickup claimed.").waitFor();
        await click("Mark collected");
        await click("Yes");
        await d.getByText("Collection recorded.").waitFor();
      }
      await click("Close assistant");
      await p.click(".orb");
      await p.screenshot({ path: "/tmp/" + actor + "mobile.png", animations: "disabled" });
      await p.setViewportSize({ width: 1440, height: 900 });
      await p.screenshot({ path: "/tmp/" + actor + "desk.png", animations: "disabled" });
      await d
        .getByText(/View listing/)
        .last()
        .click();
      await p.waitForSelector("article:focus");
      assert(!logout);
      assert.equal((await (await p.request.get(base + "/api/v1/state")).json()).me.name, actor);
      console.log(actor, "confirmed, session preserved");
      await p.close();
    }
  } finally {
    await b.close();
  }
})();
