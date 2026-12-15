const {chromium}=require("playwright");
const assert=require("node:assert/strict");
const {AxeBuilder}=require("@axe-core/playwright");
const base=process.env.PREVIEW_URL || "http://127.0.0.1:8188";
(async()=>{
const browser=await chromium.launch({args:["--no-sandbox"]});
try {
async function review(page,name){
for(const width of [320,390,768,1440]){
 await page.setViewportSize({width,height:900});
 assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,name+width);
 if([390,1440].includes(width))await page.screenshot({path:"/tmp/"+name+width+".png"});
}
const issues=(await new AxeBuilder({page}).analyze()).violations;
console.log(name,issues.map(i=>[i.id,i.nodes[0].target]));
if(issues.length)process.exitCode=1;
}
async function actor(name){
 const page=await (await browser.newContext()).newPage();
 page.setDefaultTimeout(8000);
 await page.goto(base+"/login/?demo=true");
 assert.equal(await page.locator("[data-actor]").count(),22);
 if(name==="admin")await review(page,"picker");
 await page.click('[data-actor="'+name+'"]');
 await page.click("main button[type=submit]");
 await page.waitForURL(/donations|admin-panel/);
 await review(page,name);
 return page;
}
const a=await (await browser.newContext()).newPage();
await a.goto(base+"/signup/");
await a.fill("#id_password1","Test12345");
await a.click(".secret button");
assert.equal(await a.locator("#id_password1").getAttribute("type"),"text");
await a.fill("#id_password2","bad");
assert.equal(await a.locator("#id_password2").evaluate(el=>el.checkValidity()),false);
await a.reload();
await review(a,"signup");
await a.click(".try-demo");
await a.waitForSelector(".simulation");
assert.equal(new URL(a.url()).origin,new URL(base).origin);
await a.getByText("Exit demo").click();
await a.waitForURL(new URL("/",base).href);
assert.equal(await a.locator(".simulation").count(),0);
const admin=await actor("admin"), pending=await actor("ngo2"),ngo=await actor("ngo1"),donor=await actor("donor1");
await admin.click('form[action*="/verify/"] button');
await pending.getByText("Verified NGO Recipient",{exact:false}).first().waitFor({timeout:8000});
await donor.goto(base+"/donations/post/");
await donor.fill("#id_food_item","Preview pilaf");
await donor.fill("#id_quantity","20 servings");
await donor.click("#next-btn");
await donor.fill("#id_expiry_time",new Date(Date.now()+7200000).toISOString().slice(0,16));
await donor.click("#next-btn");
await donor.click("#next-btn");
await donor.goto(base+"/donations/donor/");
await ngo.locator('[id^=donation-card-]').filter({hasText:"Preview pilaf"}).locator('button').click();
await ngo.click("#tab-claims");
await ngo.click('form[action*="/collect/"] button');
await ngo.click('[value=yes]');
await donor.locator("tr:not([id])").filter({hasText:"Preview pilaf"}).last().waitFor();
await admin.goto(base+"/analytics/report/");
await review(admin,"report");
admin.once("dialog",d=>d.accept());
await admin.click(".simulation button");
await admin.waitForSelector(".actors");
assert.equal(await admin.locator("[data-actor]").count(),22);
console.log("Demo flows passed");
}finally{await browser.close()}
})();
