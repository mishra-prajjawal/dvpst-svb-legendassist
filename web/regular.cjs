const { chromium } = require("../node_modules/playwright");
const assert = require("node:assert/strict");
const base = process.env.TEST_URL || "http://127.0.0.1:8187";
(async () => {
  const browser = await chromium.launch({ args: ["--no-sandbox"] });
  try {
    const p = await browser.newPage({ viewport: { width: 390, height: 844 } });
    p.setDefaultTimeout(10000);
    p.on("pageerror", (e) => console.log(e.message));
    await p.goto(base + "/");
    await p.getByText("Find food").click();
    assert.equal(await p.locator("select").inputValue(), "NGO");
    await p.selectOption("select", "Donor");
    const username = "test" + Date.now();
    const password = "SamplePassword923!";
    await p.fill("[name=username]", username);
    await p.fill("[name=password]", password);
    await p.fill("[name=confirm]", password);
    await p.click('[aria-label="Show Password"]');
    assert.equal(await p.locator("[name=password]").getAttribute("type"), "text");
    assert.equal(await p.locator("[name=confirm]").getAttribute("type"), "password");
    await p.fill("[name=phone]", "5550101");
    await p.fill("[name=address]", "Test street");
    await p.click("[type=submit]");
    await p.waitForURL("**/login/");
    await p.fill("[name=username]", username);
    await p.fill("[name=password]", password);
    await p.click("[type=submit]");
    await p.waitForURL("**/donations/donor/");
    await p.goto(base + "/login/?demo=true");
    await p.click("[data-actor=ngo1]");
    await p.click("[type=submit]");
    await p.waitForURL("**/donations/ngo/");
    if (process.env.TEST_AI) {
      await p.getByLabel("Open FoodConnect assistant").click();
      await p.fill('[aria-label="Ask FoodConnect"]', "What pickup do you recommend?");
      await p.click('[aria-label="Send message"]');
      await p.locator(".messenger").getByText(/View listing/).first().waitFor({ timeout: 30000 });
      await p.locator(".messenger").getByText(/View listing/).first().click();
      console.log("Streaming navigation passed");
    }
    await p.getByText("Exit demo").click();
    await p.waitForURL(base + "/");
    await p.getByText("Open dashboard").click();
    await p.waitForURL("**/donations/donor/");
    assert.ok((await p.locator("main").innerText()).includes(username));
    console.log("Registration, password controls and session restoration passed");
  } finally {
    await browser.close();
  }
})();
