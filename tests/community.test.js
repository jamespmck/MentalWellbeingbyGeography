const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const {measure, definitions, csvString} = require("../scripts/community/metrics.js");
const html = readFileSync(join(__dirname,"../outputs/community/CommunityEvidence.html"),"utf8");
const {areas, regions, councils, networks, paths, districts, services, research} =
  JSON.parse(html.match(/<script id="data" type="application\/json">(.+?)<\/script>/s)[1]);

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

const {peerProfile,findPeers,referenceMeasure,growth}=require("../scripts/community/metrics.js");
test("Research data stays aligned with public geography",()=>{
  assert.equal(Object.keys(research.k10).length,areas.length);
  assert.equal(Object.keys(research.regions).length,Object.keys(regions).length);
  assert.equal(Object.keys(research.scores.distress).length,2271);
  for(const a of areas){
    const result=research.scores.distress[a.code];
    assert.equal(Boolean(result),research.k10[a.code].distress_status==="available");
    if(result) assert.equal(result.reference_pct,research.k10[a.code].distress_pct);
  }
});
test("Every polygon, housing base and service district is accounted for",()=>{
  assert.equal(Object.keys(paths).length,2454);
  for(const a of areas){
    const [x,y,X,Y,d]=paths[a.code];
    assert.ok(x<X && y<Y && d.startsWith("M") && d.endsWith("z"));
    assert.ok(services[a.sa3]);
    assert.ok(a.irsd===null || (a.irsd>=1 && a.irsd<=10));
  }
  assert.equal(Object.keys(districts).length,80);
  assert.equal(districts.Barkly.participants,"<11");
  assert.equal(districts.ACT.providers,141);
  assert.equal(services["12001"].contacts,1729);
  assert.equal(services["12001"].ed,60);
  assert.equal(Object.values(services).filter(s=>s.ed==="n.p").length,4);
  assert.equal(Object.values(services).filter(s=>s.ed==null).length,5);
  const a=areas.find(a=>a.code==="101021007");
  assert.deepEqual([a.help_adult,a.help_adult_base,a.young_carer,a.rent_cost,a.renting_base],[84,2545,25,67,253]);
  const m=referenceMeasure(areas,"rent_cost",true);
  assert.match(m.coverage,/2,343 of 2,454/);
  assert.ok(m.rate>0 && m.rate<100);
  assert.equal(measure(areas,"rent_cost").count,undefined);
  assert.equal(growth([{erp2021:0,erp2025:6}]),null);
});
test("Peers match size, geography, optional disadvantage and never include local SA2s",()=>{
  const pool=areas.map(a=>peerProfile([a]));
  const a=areas[0];
  for(const strict of [false,true]){
    const matches=findPeers([a],pool,strict);
    assert.equal(matches.length,8);
    for(const q of matches){
      assert.notEqual(q.rows[0],a);
      assert.equal(q.remote,a.remote);
      assert.ok(!strict||Math.abs(q.median-a.irsd)<=1);
      assert.ok(q.population>=a.population/2 && q.population<=2*a.population);
    }
    assert.deepEqual(matches,findPeers([a],pool.slice().reverse(),strict));
  }
  assert.equal(findPeers([{...a,irsd:null}],pool,true).length,0);
  assert.equal(findPeers([a,{...a,remote:"other"}],pool,false).length,0);
});
