const { chromium } = require("playwright");
const { pathToFileURL } = require("node:url");
const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const { join } = require("node:path");

(async()=>{
  const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL || "chrome",headless:true});
  try{
    const p=await browser.newPage({offline:true,viewport:{width:1360,height:900}});
    p.setDefaultTimeout(10000);
    const errors=[];
    p.on("pageerror",e=>errors.push(e.message));
    const button=name=>p.getByRole("button",{name,exact:true}).click();
    const text=id=>p.locator("#"+id).textContent();
    async function file(id,name){
      const wait=p.waitForEvent("download");
      await p.click("#"+id);
      const item=await wait;
      if(process.env.PREVIEW) await item.saveAs("tmp/"+name);
      return readFile(await item.path());
    }
    await p.goto(pathToFileURL(join(__dirname,"../outputs/community/CommunityEvidence.html")).href);
    assert.equal(await p.locator("#atlas path").count(),2454);
    assert.ok(await p.locator("#atlas text").count()>0);
    await p.uncheck("#showLabels");
    assert.equal(await p.locator("#atlas text").count(),0);
    await p.check("#showLabels");
    const layers=await p.locator("#layer option").evaluateAll(opts=>opts.map(o=>o.value));
    for(const k of layers) await p.selectOption("#layer",k);
    await p.selectOption("#layer","ed");
    assert.match(await text("mapValue"),/60 per 10,000/);
    const png=await file("mapSave","atlas.png");
    assert.equal(png.readUInt32BE(16),1850);
    assert.ok(png.length>30000);
    await p.click("#nation");
    await p.click("#zoomIn");
    await p.selectOption("#inspect","101021007");
    await p.click("#mapPin");
    await button("Compare areas");
    await p.click("#pin");
    await p.selectOption("#matchRule","irsd");
    assert.match(await text("pins"),/Braidwood/);
    await p.click("#usePeers");
    assert.match(await text("facts"),/Matched SA3s/);
    const csv=(await file("compareCsv","compare.csv")).toString();
    assert.match(csv,/Pooled peers/);
    assert.match(csv,/Braidwood/);
    await button("Map");
    await p.click("#mapUse");
    assert.match(await text("title"),/Braidwood/);
    await button("Executive dashboard");
    assert.match(await text("dashboard"),/4,494/);
    await p.click("#toBoard");
    await p.selectOption("#district","Barkly");
    await p.check("#attachRegion");
    await p.fill("#doc_ask","Fund <access> & outreach");
    await p.fill("#doc_voice","Approved voice test");
    await p.click("#access summary");
    await p.fill("#serviceSource","Hidden register");
    await p.fill("#accessNote","Unreleased evidence");
    await p.click("#access details summary");
    await p.fill("#cohort","Example cohort");
    for(const [k,v] of Object.entries({eligibleGroup:100,servedGroup:40,eligibleOthers:500,servedOthers:300}))
      await p.fill("#"+k,String(v));
    const draft=(await file("word","unapproved.docx")).toString();
    assert.doesNotMatch(draft,/Approved voice test|Hidden register|Unreleased evidence/);
    await p.check("#release");
    assert.match(await text("accessStatus"),/-20.0 pp/);
    await p.fill("#servedGroup","101");
    assert.equal(await p.isChecked("#release"),false);
    await p.check("#release");
    assert.doesNotMatch(await text("preview"),/Example cohort/);
    await p.fill("#servedGroup","40");
    await p.check("#release");
    await p.check("#voiceConsent");
    const xml=(await file("word","board.docx")).toString();
    assert.match(xml,/Fund &lt;access&gt; &amp; outreach/);
    assert.match(xml,/Approved voice test/);
    assert.match(xml,/Hidden register/);
    assert.match(xml,/&lt;11/);
    for(const audience of ["grant","mp","department","inquiry","phn","council","media","board"]){
      await p.selectOption("#audience",audience);
      assert.equal(await p.isChecked("#voiceConsent"),false);
      assert.doesNotMatch(await text("preview"),/Approved voice test/);
      assert.match(await text("preview"),/Braidwood/);
    }
    await p.evaluate(()=>{window.print=()=>window.printed=document.querySelector("#printDocument")?.textContent});
    await p.click("#printPaper");
    assert.match(await p.evaluate(()=>window.printed),/Board decision paper/);
    assert.equal(await p.locator("#printDocument").count(),0);
    p.on("dialog",d=>d.accept());
    await p.locator("aside details").nth(1).locator("summary").click();
    await p.click("#territoryUse");
    assert.match(await text("title"),/indicative/);
    assert.equal(await p.inputValue("#doc_ask"),"");
    assert.equal(await p.isChecked("#release"),false);
    for(const width of [320,390,880]){
      await p.setViewportSize({width,height:820});
      for(const name of ["Map","Compare areas","Executive dashboard","Table only"]){
        await button(name);
        assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),name+" at "+width);
      }
    }
    assert.deepEqual(errors,[]);
    console.log("Offline maps, peer comparison, dashboards, documents and privacy passed.");
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
