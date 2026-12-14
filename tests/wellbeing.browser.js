const {chromium}=require("playwright");
const {pathToFileURL}=require("node:url");
const {readFile}=require("node:fs/promises");
const assert=require("node:assert/strict");

(async()=>{
  const browser=await chromium.launch({channel:process.env.CHROME_CHANNEL||"chrome",headless:true});
  try{
    const page=await browser.newPage({offline:true,viewport:{width:1440,height:950}});
    const errors=[];
    page.on("pageerror",e=>errors.push(e.message));
    page.setDefaultTimeout(6500);
    const text=id=>page.locator("#"+id).innerText();
    const download=async id=>{
      const waiting=page.waitForEvent("download");
      await page.click("#"+id);
      return readFile(await (await waiting).path(),"utf8");
    };
    await page.goto(pathToFileURL("outputs/community/CommunityEvidence.html").href);
    await page.selectOption("#layer","distress");
    assert.match(await text("mapValue"),/95% CI/);
    await page.getByRole("button",{name:"Wellbeing & investment"}).click();
    assert.match(await text("modelIntro"),/2,271/);
    assert.match(await text("alignment"),/Canada Bay/);
    assert.match(await text("alignment"),/87.00/);
    assert.match(await download("downloadSpend"),/12001/);
    if(process.env.PREVIEW){
      await page.locator("#views").evaluate(el=>el.scrollIntoView());
      await page.screenshot({path:"tmp/wellbeing.png",clip:{x:390,y:0,width:990,height:945}});
    }
    assert.equal(await page.locator("#target option").count(),8);
    assert.equal(await page.inputValue("#discoveryMethod"),"local_ridge");
    await page.click("#discoveryGeography summary");
    assert.match(await text("regionalErrors"),/Very Remote Australia/);
    assert.match(await text("modelIntro"),/6 areas/);
    await page.click("#discoveryCompare summary");
    assert.match(await download("downloadValidation"),/"sa4","full_ridge"/);
    await page.click("#discoveryFactors summary");
    assert.match(await download("downloadRanks"),/elastic_net_mean_increase_mae_pp/);
    assert.match(await page.locator("#outcomeCoverage").textContent(),/Insufficient coverage/);
    for(const method of ["expanded_ensemble","reduced_ensemble","elastic_net","structural_ridge","benchmark_ensemble","local_ridge"]){
      await page.selectOption("#discoveryMethod",method);
      assert.ok((await download("downloadModel")).includes(method));
      assert.equal((await text("modelIntro")).includes("Includes service activity"),["expanded_ensemble","reduced_ensemble","elastic_net"].includes(method));
    }
    for(const k of ["anxiety","affective","comorbidity","moderate","severe","condition","any","distress"]){
      await page.selectOption("#target",k);
      assert.match(await download("downloadModel"),/expected_pct/);
      assert.doesNotMatch(await download("txt"),/expected_pct|held-out|experimental/i);
    }
    await page.click("#solve");
    assert.match(await text("portfolioResult"),/Enter a budget/);
    for(const [k,v] of Object.entries({budget:400,period:"2026",unit:"test outcome",years:2,discount:0}))
      await page.fill("#"+k,String(v));
    await page.click("#addPackage");
    for(const [k,v] of Object.entries({name:"Test <outreach>",cost:350,source:"Synthetic only",cash:210,social:25,low:50,high:150,outcomes:12}))
      await page.fill("#packageList [name="+k+"]",String(v));
    await page.click("#solve");
    assert.match(await text("portfolioResult"),/20.0%/);
    assert.match(await text("portfolioResult"),/Test <outreach>/);
    const report=JSON.parse(await download("savePlan"));
    assert.equal(report.scenarios.base.best.cost,350);
    assert.equal(report.scenarios.base.best.netBenefit,120);
    assert.doesNotMatch(await download("txt"),/Synthetic only|Test <outreach>/);
    await page.fill("#budget","300");
    assert.ok(await page.isDisabled("#savePlan"));
    await page.click("#solve");
    assert.match(await text("portfolioResult"),/No investment/);
    page.on("dialog",d=>d.accept());
    await page.setInputFiles("#loadPlan",{name:"saved.json",mimeType:"application/json",buffer:Buffer.from(JSON.stringify(report))});
    await page.getByText(/20.0%/).first().waitFor();
    assert.equal(await page.inputValue("#budget"),"400");
    for(const width of [320,390,880,1060]){
      await page.setViewportSize({width,height:820});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"overflow at "+width);
    }
    assert.deepEqual(errors,[]);
    console.log("Research and portfolio browser tests passed");
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
