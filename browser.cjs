const assert = require('node:assert/strict');
const {chromium}=require('playwright');
const {AxeBuilder}=require('@axe-core/playwright');
(async()=>{
 const browser=await chromium.launch({args:['--no-sandbox']});
 try {
 for(const width of [390,1440]){
 const context=await browser.newContext({viewport:{width,height:844}});
 const page=await context.newPage();
 for(const path of ['/','/login/','/signup/?role=NGO','/docs/','/missing/']){
 const response=await page.goto('http://127.0.0.1:8188'+path);
 const issues=(await new AxeBuilder({page}).analyze()).violations;
 const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
 console.log(width,path,response.status(),overflow,issues.map(i=>[i.id,i.nodes[0].target]));
 if(issues.length||overflow||response.status()!==(path==='/missing/'?404:200))process.exitCode=1;
 if(path==='/')await page.screenshot({path:'/tmp/fc'+width+'.jpg'});
 }
 await page.goto('http://127.0.0.1:8188/');
 await page.keyboard.press('Tab');
 await page.keyboard.press('Enter');
 assert.equal(new URL(page.url()).hash, '#main');
 await page.emulateMedia({reducedMotion:'reduce',contrast:'more'});
 assert.equal(await page.locator('header').evaluate(el=>getComputedStyle(el).backdropFilter),'none');
 for (const [name,role] of [['Donate food','Donor'],['Find food','NGO']]) {
   const link = page.getByRole('link',{name,exact:true});
   assert.equal(await link.evaluate(el=>getComputedStyle(el).transitionDuration),'0s');
   await link.click();
   await page.waitForURL('**/signup/?role='+role);
   assert.equal(await page.locator('#id_role').inputValue(),role);
   assert.equal(await page.locator('#doc-upload-wrapper').isVisible(),role==='NGO');
   await page.goBack();
 }
 console.log(width,'Skip link, accessibility preferences and signup roles passed');
 await context.close();
 }
 }finally {await browser.close()}
})();
