const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const {measure, definitions, csvString} = require("../scripts/community/metrics.js");
const html = readFileSync(join(__dirname,"../outputs/community/CommunityEvidence.html"),"utf8");
const {areas, regions, councils, networks} = JSON.parse(html.match(/application\/json">(.+?)<\/script>/s)[1]);

test("All areas and regional sources pass coverage and range checks",()=>{
  assert.equal(new Set(areas.map(r=>r.code)).size,2454);
  assert.deepEqual([regions,councils,networks].map(o=>Object.keys(o).length),[340,547,31]);
  for(const a of areas) {
    assert.equal(regions[a.region].sa3,a.sa3);
    assert.ok(networks[a.phn]);
    for(const k of Object.keys(definitions)){
      const m=measure([a],k);
      assert.ok(m.status);
      if(m.rate!=null) assert.ok(m.rate>=0 && m.rate<=100 && m.den>=100);
      if(m.error!=null) assert.ok(m.low<=m.rate && m.rate<=m.high && m.error<=50);
    }
  }
  assert.equal(networks.PHN101.patient2024,104);
  assert.equal(networks.PHN101.service2015,475);
  assert.equal(councils["Albury · New South Wales"].homeless,168);
});
test("ABS worked example for Canada Bay matches independent area error calculation",()=>{
  const m=measure(areas.filter(a=>a.sa3==="12001"),"any");
  assert.deepEqual([m.count,m.den,m.rate,m.error,m.low,m.high].map(x=>+x.toFixed(1)),[11899,69747,17.1,9.6,13.9,20.3]);
});
test("No partial totals, no conversion of missing or withheld figures to zero",()=>{
  const b=areas.find(a=>a.name==="Braidwood");
  assert.equal(measure([b],"both").count,82);
  for(const flag of ["excluded","unreliable","small","missing"]) {
    const a=areas.find(r=>r.any[0]===flag);
    assert.equal(measure([a,b],"any").count,undefined);
    assert.equal(measure([a],"any").rate,undefined);
    assert.equal(measure([a],"homeless").count,a.homeless);
  }
  assert.equal(measure([{erp2025:null},b],"erp2025").count,undefined);
  assert.equal(measure([{vehicle:0,vehicle_base:100}],"vehicle").rate,0);
  assert.equal(measure([{vehicle:1,vehicle_base:99}],"vehicle").rate,undefined);
  assert.equal(measure([{vehicle:1,vehicle_base:100},{vehicle:99,vehicle_base:900}],"vehicle").rate,10);
  assert.match(csvString([['=cmd','a"b',0,null]]), /"'=cmd","a""b","0",""/);
});
