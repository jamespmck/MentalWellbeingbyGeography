"use strict";
// One evaluator for the offline UI and batch use. All amounts are incremental real AUD.
function analysePortfolio(input) {
  const {budget, years, discount, floor, objective, packages, unit, period} = input;
  const objectives = ["netBenefit","cashNet","outcomes","roi"];
  const valid = (v,lo=0,hi=1e12)=>Number.isFinite(v) && v>=lo && v<=hi;
  const text = v=>typeof v==="string" && !!v.trim();
  if(!valid(budget,1) || !Number.isInteger(years) || !valid(years,1,50) ||
     !valid(discount,0,100) || !valid(floor,0,budget) || !objectives.includes(objective) ||
     !text(unit) || !text(period)) throw Error("Enter a budget, price year, outcome unit, 1–50 years, discount rate and feasible priority floor.");
  if(!Array.isArray(packages) || !packages.length || packages.length>16)
    throw Error("Supply between one and sixteen packages.");
  const seen=new Set();
  const factor=Array.from({length:years},(_,i)=>(1+discount/100)**(-i-1)).reduce((a,b)=>a+b);
  const rows=packages.map(p=>{
    if(![p.name,p.area,p.source].every(text) || !valid(p.cost,1) ||
       ![p.cash,p.social,p.outcomes].every(n=>valid(n,-1e10,1e10)) ||
       !valid(p.low,0,100) || !valid(p.high,100,500) ||
       typeof p.priority!=="boolean" || typeof p.group!=="string")
      throw Error("Check every package, source, cost, effect and sensitivity range.");
    const key=JSON.stringify([p.name.trim().toLowerCase(),p.area.trim().toLowerCase()]);
    if(seen.has(key)) throw Error("Duplicate area and package name.");
    seen.add(key);
    return {...p, group:p.group.trim().toLowerCase()};
  });
  function totals(cost,cash,social,outcomes,priority) {
    const cashNet=cash-cost, netBenefit=cashNet+social;
    return {cost,cash,social,outcomes,priority,cashNet,netBenefit,unspent:budget-cost,
      roi:cost?cashNet/cost:null, socialRatio:cost?(cash+social)/cost:null,
      costPerOutcome:outcomes>0?cost/outcomes:null};
  }
  const scenarios={};
  for(const scenario of ["base","low","high"]){
    const options=rows.map(p=>{
      // Negative flows become more adverse in the low case.
      const scaled=v=>v*(scenario==="base"?1:p[v<0?(scenario==="low"?"high":"low"):scenario]/100);
      return totals(p.cost,scaled(p.cash)*factor,scaled(p.social)*factor,scaled(p.outcomes),p.priority?p.cost:0);
    });
    let best=null;
    const selected=[], used=new Set();
    function visit(i,cost,cash,social,outcomes,priority){
      if(cost>budget) return;
      if(i===rows.length){
        if(priority<floor) return;
        const t=totals(cost,cash,social,outcomes,priority);
        const score=t[objective]??0;
        if(!best || score>best.score || (score===best.score && cost<best.cost))
          best={...t,score,selected:[...selected]};
        return;
      }
      visit(i+1,cost,cash,social,outcomes,priority);
      const g=rows[i].group, o=options[i];
      if(g && used.has(g)) return;
      selected.push(i);
      if(g) used.add(g);
      visit(i+1,cost+o.cost,cash+o.cash,social+o.social,outcomes+o.outcomes,priority+o.priority);
      selected.pop();
      if(g) used.delete(g);
    }
    visit(0,0,0,0,0,0);
    if(!best) throw Error("No combination meets the budget, priority floor and exclusions.");
    const fixed=scenario==="base"?best.selected:scenarios.base.best.selected;
    const sum=k=>fixed.reduce((s,i)=>s+options[i][k],0);
    scenarios[scenario]={best,options,basePlan:totals(...["cost","cash","social","outcomes","priority"].map(sum))};
  }
  return {status:"Conditional scenario only. Validate effects, costs, overlap and equity before deciding.",input,scenarios};
}
if(typeof module!=="undefined"){
  module.exports={analysePortfolio};
  if(require.main===module){
    const fs=require("node:fs");
    try{
      const input=JSON.parse(fs.readFileSync(process.argv[2],"utf8").replace(/^\uFEFF/,""));
      process.stdout.write(JSON.stringify(analysePortfolio(input.input||input),null,2)+"\n");
    }catch(error){console.error(error.message);process.exitCode=1}
  }
}
