const { chromium } = require("playwright");
const assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({ args: ["--no-sandbox"] });
  try {
    const p = await b.newPage({ viewport: { width: 390, height: 844 } });
    p.setDefaultTimeout(15000);
    p.on("pageerror", (e) => console.log(e.message));
    await p.goto((process.env.TEST_URL || "http://localhost:8188") + "/login/?demo=true");
    const gate = p.getByText("Continue", { exact: true });
    if (await gate.isVisible()) await gate.click();
    await p.click("[data-actor=donor1]");
    await p.click("form [type=submit]");
    await p.click(".orb");
    const d = p.locator(".messenger");
    const click = (label) => d.getByRole("button", { name: label, exact: true }).last().click();
    assert.equal(await d.locator(".top").innerText(), "FoodAssist");
    assert.equal(
      await d.locator(".composer textarea").evaluate((e) => getComputedStyle(e).borderTopWidth),
      "0px"
    );
    await click("Donate food");
    await d.getByLabel("Quantity", { exact: true }).fill("20 servings");
    for (const greeting of ["Hello world", "Hello"]) {
      await p.fill(".composer textarea", greeting);
      await p.press(".composer textarea", "Enter");
      await d.locator(".reply").last().getByText(/Resume draft/).waitFor();
      assert.equal(await d.locator(".slide, details summary").count(), 0);
    }
    await p.fill(".composer textarea", "Can you list options?");
    await p.press(".composer textarea", "Enter");
    await d.locator(".options").waitFor();
    assert(!(await d.getByLabel("Quantity", { exact: true }).isVisible()));
    await click("Resume draft");
    assert.equal(await d.getByLabel("Quantity", { exact: true }).inputValue(), "20 servings");
    await click("My listings");
    await d.locator(".slide").first().waitFor();
    await p.waitForTimeout(500);
    await p.screenshot({ path: "/tmp/fa-mobile.png" });
    await click("Next listing");
    await p.waitForTimeout(500);
    await click("Previous listing");
    await click("Bad response");
    await p.waitForTimeout(300);
    const bounds = await d.locator(".feedback-box").boundingBox();
    assert(bounds.x >= 0 && bounds.x + bounds.width <= 390);
    await p.screenshot({ path: "/tmp/fa-feedback.png" });
    await d.getByText("Not helpful", { exact: true }).click();
    await d.getByLabel("Additional details").fill("Sample feedback");
    const submit = await d.getByRole("button", { name: "Submit" }).boundingBox();
    assert(submit.width > 60);
    await click("Submit");
    await d.locator('[aria-label="Bad response"][aria-pressed=true]').waitFor();
    for (const width of [320, 390, 768, 1440]) {
      await p.setViewportSize({ width, height: 844 });
      await p.waitForTimeout(250);
      assert(await d.evaluate((e) => e.scrollWidth <= e.clientWidth));
    }
    await p.screenshot({ path: "/tmp/fa-desktop.png" });
    await click("Good response");
    await d.locator('[aria-label="Good response"][aria-pressed=true]').waitFor();
    await click("Bad response");
    await d.locator(".feedback-box").waitFor();
    await click("Cancel");
    await click("Close assistant");
    console.log("Greetings, options, resume, carousel, feedback, responsive layout passed");
  } finally {
    await b.close();
  }
})();
