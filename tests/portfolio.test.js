const {test}=require("node:test");
const assert=require("node:assert/strict");
const {analysePortfolio}=require("../wellbeing/portfolio.js");
function option(name,cost,cash,outcomes,priority=false,group="") {
  return {area:"Fictional",name,cost,cash,outcomes,priority,group,source:"Synthetic arithmetic test",social:0,low:50,high:150};
}
const plan={budget:100,years:1,discount:0,unit:"test units",period:"2026",floor:0,objective:"outcomes",
  packages:[option("A",60,105,8),option("B",50,60,6,true),option("C",50,60,6)]};
const solve=extras=>analysePortfolio({...plan,...extras}).scenarios.base.best;
test("exact constrained solution beats a greedy choice and respects exclusion and priority",()=>{
  assert.deepEqual(solve().selected,[1,2]);
  assert.deepEqual(solve({objective:"roi"}).selected,[0]);
  assert.deepEqual(solve({objective:"cashNet",floor:50}).selected,[1,2]);
  assert.deepEqual(solve({packages:plan.packages.map(p=>({...p,group:"overlap"}))}).selected,[0]);
  assert.throws(()=>solve({floor:60}),/No combination/);
  assert.deepEqual(solve({budget:49}).selected,[]);
});
test("separate cash ROI, incremental social return, outcomes and discounted flows",()=>{
  const p={...option("A",100,110,4),social:55};
  const s=analysePortfolio({...plan,discount:10,years:2,packages:[p]}).scenarios;
  const expected=110/1.1+110/1.21;
  assert.ok(Math.abs(s.base.best.roi-(expected-100)/100)<1e-9);
  assert.ok(Math.abs(s.base.best.socialRatio-1.5*expected/100)<1e-9);
  assert.equal(s.base.best.costPerOutcome,25);
  assert.equal(s.low.basePlan.outcomes,2);
  assert.equal(s.high.basePlan.outcomes,6);
  assert.equal(s.low.basePlan.cost,100);
  assert.deepEqual(solve({objective:"cashNet",packages:[option("loss",90,20,10)]}).selected,[]);
});
test("missing evidence, repeated names, unsafe counts and invalid uncertainty stop the run",()=>{
  for(const changes of [{source:" "},{low:110},{high:90},{cost:0},{social:NaN},{cash:null},{outcomes:Infinity}]){
    assert.throws(()=>solve({packages:[{...plan.packages[0],...changes}]}));
  }
  assert.throws(()=>solve({packages:[plan.packages[0],plan.packages[0]]}));
  assert.throws(()=>solve({years:0}));
});
