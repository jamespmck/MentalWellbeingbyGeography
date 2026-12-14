// Experimental results never enter the brief or paper builders.
const research=data.research;
const dollars=n=>n==null?"—":n.toLocaleString("en-AU",{style:"currency",currency:"AUD",maximumFractionDigits:2});
const pp=n=>n==null?"—":(n>0?"+":"")+n.toFixed(2)+" pp";
const pretty=k=>k.replaceAll("_"," ").replace(/^./,x=>x.toUpperCase());
function k10Description(d){
  return (d.distress_pct==null?"":`95% CI ${pct(d.distress_lower95)}–${pct(d.distress_upper95)} · `)+modelStatus[d.distress_status];
}
function researchTable(headings,rows){
  return `<table><thead><tr>${headings.map(s=>`<th scope="col">${esc(s)}</th>`).join("")}</tr></thead><tbody>${rows.map(row=>
    `<tr><th scope="row">${esc(row[0])}</th>${row.slice(1).map(s=>`<td>${esc(s)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}
if(research){
  $("target").innerHTML=options(Object.entries(research.targets).map(([k,t])=>[k,t.label+" · "+t.period]));
  $("target").onchange=renderResearch;
}
function renderResearch(){
  const k=$("target").value, t=research.targets[k], models=research.metrics.filter(m=>m.target===k);
  const metric=name=>models.find(m=>m.model===name).mae_pp.toFixed(2);
  const source=k==="condition"?"reported Census share":"published ABS estimate";
  const descriptions=selected.map(a=>{
    const s=research.scores[k][a.code], d=research.k10[a.code], m=k==="distress"?null:measure([a],k);
    const reference=k==="distress"?d.distress_pct:m.rate;
    const quality=k==="distress"?k10Description(d):info(m);
    return [a,reference,quality,s];
  });
  const complete=descriptions.every(([,r,,s])=>r!=null && s);
  let catchment="";
  if(selected.length>1){
    if(complete){
      const bases=selected.map(a=>k==="distress"?research.k10[a.code].distress_base:k==="condition"?a.condition_base:a.any[2]);
      const pooled=col=>sum(descriptions.map(([,r,,s],i)=>bases[i]*(col==="source"?r:s.ensemble)))/sum(bases);
      const local=pooled("source"), expected=pooled("expected");
      catchment=`<div class="researchCallout"><b>${esc(title)}</b><br>${pct(local)} reference · ${pct(expected)} expected · ${pp(local-expected)} difference<br><small>SA2 shares weighted by each outcome’s population base. Rounding can differ from pooled counts.</small></div>`;
    }else{
      catchment='<p class="notice">The catchment comparison is withheld because one or more areas lack eligible data.</p>';
    }
  }
  $("modelIntro").innerHTML=`<p><b>${esc(t.kind)} · ${esc(t.scope)}</b></p>
    <p>Each expected share is the average of three predictions made while holding out the area’s entire primary health network. The difference is the ${source} minus that prediction, in percentage points (pp).</p>
    ${catchment}<p><b>${metric("ensemble")} pp average absolute error</b> across ${fmt(models[0].n)} areas, compared with ${metric("mean")} pp for the training mean.</p>
    <p class="sub">${esc(t.source)}. Same-period comparisons can share inputs with the source. Estimates do not measure service effects or predict future demand. Source confidence intervals describe only the ABS estimates. A dash means insufficient data or quality.</p>`;
  $("modelRows").innerHTML=researchTable(["SA2",k==="condition"?"Reported":"ABS estimate","Expected","Difference","Source quality"],descriptions.map(([a,r,q,s])=>
    [a.name,pct(r),pct(s?.ensemble),pp(s?.difference_pp),q+(s?.imputed?" · "+s.imputed+" imputed predictors":"")]));
  const effects=research.importance.filter(v=>v.target===k), groups=effects.filter(v=>v.level==="domain");
  const max=Math.max(.001,...groups.map(g=>g.delta_mae_pp));
  $("importance").innerHTML=groups.map(v=>`<div class="researchBar"><b>${pretty(v.variable)}</b>
    <div class="track"><i style="width:${100*Math.max(0,v.delta_mae_pp)/max}%"></i></div><span>${pp(v.delta_mae_pp)}</span></div>`).join("")+
    "<details><summary>Individual predictors and variation across folds</summary>"+researchTable(["Predictor","Mean change","Minimum","Maximum"],
    effects.filter(v=>v.level==="feature").map(v=>[pretty(v.variable),pp(v.delta_mae_pp),pp(v.minimum),pp(v.maximum)]))+"</details>";
  $("modelResults").innerHTML="<h4>Accuracy in held-out networks</h4>"+researchTable(["Method","Mean absolute error","Root mean squared error"],
    models.map(m=>[({mean:"Training mean",ridge:"Ridge regression",forest:"Random forest",boosting:"Gradient boosting",ensemble:"Combined"})[m.model],m.mae_pp.toFixed(2)+" pp",m.rmse_pp.toFixed(2)+" pp"]));
  $("downloadModel").onclick=()=>save(csvString([["sa2","area","source","period","outcome","scope","kind","reference_pct","expected_pct","difference_pp","imputed_features","source_quality","model_mae_pp","limitations"],
    ...descriptions.map(([a,r,q,s])=>[a.code,a.name,t.source,t.period,t.label,t.scope,t.kind,r,s?.ensemble,s?.difference_pp,s?.imputed,q,metric("ensemble"),"Experimental held-out comparison. No causal or funding inference."])]),"Research-"+k+".csv","text/csv");
  const rows=[...new Set(selected.map(a=>a.sa3))].map(code=>research.regions[code]);
  const note="2022 ABS modelled adult K10. 2021–22 AIHW per resident in current AUD. Whole SA3. Partial public expenditure only. Excludes fees from total. Descriptive comparison only.";
  $("alignment").innerHTML=rows.map(r=>`<h4>${esc(r.region)} · SA3 ${r.sa3}</h4>
    <p>${r.distress_pct==null?"Distress unavailable · "+r.sa2_usable+" of "+r.sa2_total+" components usable":
      "High or very high K10 distress · "+pct(r.distress_pct)+" (95% CI "+pct(r.lower95)+"–"+pct(r.upper95)+")"+(r.status==="caution"?" · use caution":"")}</p>
    ${researchTable(["2021–22 per resident","Medicare","Prescriptions","Combined"],[["Public benefits",dollars(r.mbs),dollars(r.pbs),dollars(r.benefits_per_capita)]])}
    <p class="sub">Medicare fees charged · ${dollars(r.fees)} per resident.</p>
    <div class="researchCallout">${r.difference_aud==null?"No comparable median available.":`${dollars(r.median_benefits)} median across ${r.matched_regions} other regions. Local difference ${dollars(r.difference_aud)} per resident.`}</div>`).join("");
  const keys=Object.keys(rows[0]);
  $("downloadSpend").onclick=()=>save(csvString([[...keys,"method","scope"],...rows.map(r=>[...keys.map(k=>r[k]),"Median of at least 5 other regions within 2 pp of adult K10",note])]),"SA3-benefits.csv","text/csv");
}

let currentPlan;
const planFields=["budget","years","discount","floor","objective","period","unit"];
function invalidatePlan(){
  currentPlan=null;
  $("savePlan").disabled=true;
  $("portfolioResult").replaceChildren();
}
$("allocation").oninput=invalidatePlan;
function readInputs(root){
  const entries=[...root.querySelectorAll("input,select")];
  return Object.fromEntries(entries.map(el=>[el.name||el.id,el.type==="number"?el.valueAsNumber:el.type==="checkbox"?el.checked:el.value.trim()]));
}
function addPackage(values){
  const box=document.createElement("fieldset");
  box.innerHTML=`<legend>Funding package</legend>
    <div class="scenarioGrid">
    <label>Intervention<input name="name" maxlength="100"></label>
    <label>Area<input name="area" maxlength="220" value="${esc(title)}"></label>
    <label>Total cost today ($)<input name="cost" type="number" min="1"></label>
    <label>Annual cash savings ($)<input name="cash" type="number"></label>
    <label>Other annual social value ($)<input name="social" type="number"></label>
    <label>Additional outcomes in total<input name="outcomes" type="number"></label>
    <label>Low effect (% of base)<input name="low" type="number" min="0" max="100"></label>
    <label>High effect (% of base)<input name="high" type="number" min="100" max="500"></label>
    <label>Exclusion group (optional)<input name="group" maxlength="80"></label>
    </div>
    <label>Evidence, period and assumptions<input name="source" maxlength="450"></label>
    <label class="consent"><input type="checkbox" name="priority"> Priority package</label>
    <button class="link">Remove package</button>`;
  if(values) for(const el of box.querySelectorAll("input")){
    if(el.type==="checkbox") el.checked=values[el.name];
    else el.value=values[el.name];
  }
  box.querySelector("button").onclick=()=>{box.remove();invalidatePlan();$("addPackage").disabled=false};
  $("packageList").append(box);
  if(!values) box.querySelector("input").focus();
  $("addPackage").disabled=$("packageList").childElementCount>=16;
  invalidatePlan();
}
$("addPackage").onclick=()=>addPackage();
$("loadPlan").onchange=async e=>{
  const file=e.target.files[0];
  if(!file) return;
  try{
    if(file.size>250000) throw Error("File exceeds the scenario size limit.");
    const parsed=JSON.parse(await file.text()), plan=parsed.input||parsed;
    analysePortfolio(plan);
    if($("packageList").childElementCount && !confirm("Replace the current packages with this scenario?")) return;
    $("packageList").replaceChildren();
    for(const k of planFields) $(k).value=plan[k];
    plan.packages.forEach(addPackage);
    $("solve").click();
  }catch(err){$("portfolioResult").textContent="Could not load scenario. "+err.message}
  finally{e.target.value=""}
};
$("solve").onclick=()=>{
  invalidatePlan();
  const fields=readInputs($("allocation"));
  const plan=Object.fromEntries(planFields.map(k=>[k,fields[k]]));
  plan.packages=[...$("packageList").children].map(readInputs);
  try{currentPlan=analysePortfolio(plan)}
  catch(e){$("portfolioResult").textContent=e.message;return}
  const results=currentPlan.scenarios, best=results.base.best;
  const picked=r=>r.selected.map(i=>plan.packages[i].name+" · "+plan.packages[i].area).join(", ")||"No investment";
  const ratio=r=>r==null?"—":r.toFixed(2)+"×";
  $("portfolioResult").innerHTML=`<h4>Best feasible combination under these assumptions</h4>
    <div class="researchCallout"><b>${esc(picked(best))}</b><br>${dollars(best.cost)} committed · ${dollars(best.unspent)} unspent · ${dollars(best.priority)} priority spend</div>
    <p>${esc(currentPlan.status)}</p>
    <div class="scroll">${researchTable(["Base plan","Cash ROI","Social benefit / cost","Net benefit",plan.unit,"Cost / outcome"],["low","base","high"].map(k=>{
      const r=results[k].basePlan;
      return [pretty(k),pct(r.roi==null?null:r.roi*100),ratio(r.socialRatio),dollars(r.netBenefit),fmt(r.outcomes),dollars(r.costPerOutcome)];
    }))}</div>
    <p class="sub">Cash ROI divides net cash savings by cost. Social benefit per dollar includes both cash and additional social value. Net benefit includes both less costs. Values are discounted to the start in ${esc(plan.period)} dollars.</p>
    <h4>If the choice is recalculated</h4><p>Low · ${esc(picked(results.low.best))}<br>High · ${esc(picked(results.high.best))}</p>
    <div class="scroll">${researchTable(["Package","Cost","Cash ROI","Social benefit / cost",plan.unit],results.base.options.map((r,i)=>[plan.packages[i].name+" · "+plan.packages[i].area,dollars(r.cost),pct(r.roi*100),ratio(r.socialRatio),fmt(r.outcomes)]))}</div>`;
  $("savePlan").disabled=false;
};
$("savePlan").onclick=()=>save(JSON.stringify(currentPlan,null,2),"Investment-scenario.json","application/json");
$("clearPlan").onclick=()=>{
  if(!confirm("Clear the assumptions and packages across all areas?")) return;
  $("packageList").replaceChildren();
  for(const k of planFields) $(k).value=k==="objective"?"outcomes":k==="floor"?"0":"";
  $("addPackage").disabled=false;
  invalidatePlan();
};
