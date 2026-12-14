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
const discovery=research?.discovery;
const comparisonNames={
  benchmark_ridge:"25 predictors",local_ridge:"Expanded SA2",sa3_ridge:"Add SA3 context",sa4_ridge:"Also add SA4 context",
  structural_ridge:"All regional context",sa3_service_ridge:"Context + SA3 activity",sa4_service_ridge:"Context + SA4 activity",
  full_ridge:"Context + all activity",sensitivity_ridge:"Also add allocated counts",elastic_net:"Elastic Net",
  varying_intercepts:"Regional intercepts",benchmark_ensemble:"25 predictors · combined",
  expanded_ensemble:"Full · combined",reduced_ensemble:"Selected · combined"
};
function variableName(k){
  const names={density_log:"Population density (log)",age15_24:"Residents aged 15–24",age65_plus:"Residents aged 65+",
    assistance:"Need for core activity assistance",rent_cost:"Rent above 30% of imputed income",income:"Median weekly household income",
    vehicle:"Dwellings without a motor vehicle",english:"Limited spoken English",alone:"One-person households",
    seifa_irsd:"Relative disadvantage (IRSD)",seifa_ieo:"Education and occupation (IEO)",
    seifa_ier:"Economic resources (IER)",seifa_irsad:"Advantage and disadvantage (IRSAD)"};
  if(names[k]) return names[k];
  if(definitions[k]) return definitions[k][0];
  const labels={
    g43_migtn_lvd_diff_add_1_yr_ago_p:"Different address one year earlier (15+)",
    g43_non_sch_qual_cert3a4_level_p:"Certificate III or IV (15+)",
    g43_non_sch_qual_cert1a2_level_p:"Certificate I or II (15+)",
    g43_non_sch_qual_advnd_dip_dip_p:"Diploma or advanced diploma (15+)",
    g43_non_sch_qual_gr_dip_gr_crt_p:"Graduate diploma or certificate (15+)",
    median_2019_20:"Median personal income",household_size:"Average household size",
    language_pol_cl_mandarin_tot_share:"Mandarin spoken at home",
    language_pol_cl_tot_tot_share:"Chinese languages spoken at home",
    language_pol_ial_tot_tot_share:"Languages spoken at home (ABS IAL group)",
    language_pol_sal_tot_tot_share:"Languages spoken at home (ABS SAL group)",
    language_pol_cl_oth_tot_share:"Other Chinese languages spoken at home",
    language_pol_oth_uolse_nwornaa_share:"Other languages and limited spoken English",
    sa3_aihw__2021_22_total_prescriptions_dispensed_prescriptions_rate_per_10_000_population:"SA3 · mental health prescriptions per 10,000",
    sa3_aihw__2021_22_total_medicare_services_delivered_all_providers_patients_rate_per_10_000_population:"SA3 · Medicare mental health patients per 10,000",
    sa3_aihw__2021_22_total_medicare_services_delivered_psychiatrist_patients_rate_per_10_000_population:"SA3 · psychiatrist patients per 10,000"
  };
  if(labels[k]) return labels[k];
  if(k.startsWith("qs_")){
    const field=k.slice(3).replace(/^(people_and_population|housing|families|unpaid_work_and_care|dwellings|australian_defence_force_service|income_and_work|education)_/,"")
      .replace(/people_ag_|people_aged_1_|occupied_private_dwelli_|occupied_priv_|occupied_private_|all_families_|number_of_hour_|employed_pe_|people_aged_15_|service_pe_|level_of_highest_educational_attain_|age_all_people_/g,"")
      .replace("employment_status_of_couple_familie_","couples_").replace("institution_att_","institution_").replace(/_pct$/,"");
    return pretty(field)+" (%)";
  }
  const [level,field]=k.split("__");
  if(field?.startsWith("other_")) return level.toUpperCase()+" · other areas · "+variableName(field.slice(6));
  return (field?level.toUpperCase()+" · ":"")+pretty((field||k).replace(/^qs_/,"").replace("2021_22_total_","").replace("language_pol_","language_").replace("_tot_share"," spoken at home").replace("_pct"," (%)").replace("uolse_nwornaa","limited_english"));
}
function renderExperiments(k){
  const rows=discovery.metrics.filter(m=>m.target===k);
  const find=(name,geo)=>rows.find(r=>r.model===name && r.split===geo);
  const compare=Object.entries(comparisonNames).filter(([key])=>!(k==="condition" && ["sa3_service_ridge","sensitivity_ridge"].includes(key)));
  const table=items=>researchTable(["Method","Mean inputs","PHN error","SA4 error"],items.map(([name,label])=>{
    const m=find(name,"phn"),other=find(name,"sa4");
    return [label,m.features.toFixed(1),m.mae_pp.toFixed(3)+" pp",other?other.mae_pp.toFixed(3)+" pp":"—"];
  }));
  $("modelResults").innerHTML="<h4>Ridge regression</h4>"+table(compare.filter(([n])=>n.endsWith("_ridge")))+
    "<p class='sub'>Context uses other SA2s in the same region. Service tests add activity to regional context. The allocated counts test adds historical disability and social security data converted from 2016 areas. The Census comparison excludes measures ending after 2021.</p><h4>Other methods</h4>"+
    table(compare.filter(([n])=>!n.endsWith("_ridge")))+"<p class='sub'>Combined models average ridge regression, a random forest and gradient boosting. Selection uses Elastic Net. Inputs vary across folds. The regional intercept count excludes the group indicators.</p>";
  $("downloadValidation").onclick=()=>save(csvString([["outcome","holdout","method","areas","mean_inputs","mean_absolute_error_pp","root_mean_squared_error_pp","bias_pp"],...rows.map(r=>[k,r.split,r.model,r.n,r.features,r.mae_pp,r.rmse_pp,r.bias_pp])]),"Methods-"+k+".csv","text/csv");
  const ranks=discovery.rankings[k];
  $("importance").innerHTML=researchTable(["Measure","Level","Period","Selected","Error increase"],ranks.map(r=>[
    variableName(r.feature),r.block==="benchmark"?"SA2":r.block.replace("_activity"," activity").toUpperCase(),r.period,r.folds_selected+" of 5",r.mean_effect_pp.toFixed(3)+" pp"]));
  $("downloadRanks").onclick=()=>save(csvString([["outcome","feature","label","domain","block","period","folds_tested","folds_selected","elastic_net_mean_increase_mae_pp"],
    ...ranks.map(r=>[k,r.feature,variableName(r.feature),r.domain,r.block,r.period,r.folds_tested,r.folds_selected,r.mean_effect_pp])]),"Predictors-"+k+".csv","text/csv");
}
if(discovery){
  $("candidateCount").textContent=fmt(discovery.candidates);
  $("target").innerHTML=options(Object.entries(research.targets).map(([k,t])=>[k,t.label+" · "+t.period]));
  $("discoveryMethod").innerHTML=options(Object.entries(discovery.choices));
  $("target").onchange=$("discoveryMethod").onchange=renderResearch;
  $("outcomeCoverage").innerHTML=researchTable(["Outcome","Eligible SA2s","Model"],discovery.coverage.map(r=>[
    r.outcome,fmt(r.eligible),r.fitted?"Tested":"Insufficient coverage"]));
}
function renderResearch(){
  const k=$("target").value, t=research.targets[k], method=$("discoveryMethod").value;
  const metrics=discovery.metrics.filter(m=>m.target===k && m.split==="phn");
  const metric=name=>metrics.find(m=>m.model===name);
  const model=metric(method), benchmark=metric(method==="local_ridge"||method==="structural_ridge"?"benchmark_ridge":"benchmark_ensemble");
  const source=k==="condition"?"reported Census share":"published ABS estimate";
  const descriptions=selected.map(a=>{
    const expected=discovery.estimates[k][a.code]?.[method];
    if(discovery.information[k]){
      const m=discovery.information[k][a.code];
      return {a,expected,reference:m.rate,base:m.base,quality:m.rate==null?modelStatus[m.status]||"Outside coverage":
        `95% CI ${pct(m.lower)}–${pct(m.upper)} · ABS model`};
    }
    if(k==="distress"){
      const d=research.k10[a.code];
      return {a,expected,reference:d.distress_pct,base:d.distress_base,quality:k10Description(d)};
    }
    const m=measure([a],k);
    return {a,expected,reference:m.rate,base:m.den,quality:info(m)};
  });
  const complete=descriptions.every(r=>r.reference!=null && r.expected!=null && r.base>0);
  let catchment="";
  if(selected.length>1){
    if(complete){
      const pooled=col=>sum(descriptions.map(r=>r.base*r[col]))/sum(descriptions.map(r=>r.base));
      const local=pooled("reference"), expected=pooled("expected");
      catchment=`<div class="researchCallout"><b>${esc(title)}</b><br>${pct(local)} reference · ${pct(expected)} expected · ${pp(local-expected)} difference<br><small>SA2 shares weighted by each outcome’s population base. Rounding can differ from pooled counts.</small></div>`;
    }else{
      catchment='<p class="notice">The catchment comparison is withheld because one or more areas lack eligible data.</p>';
    }
  }
  const byRegion=discovery.remoteness.filter(r=>r.target===k && r.model===method);
  $("regionalErrors").innerHTML=researchTable(["Remoteness","Eligible areas","Mean absolute error","Mean difference"],byRegion.map(r=>
    [r.remote,fmt(r.n),r.mae_pp.toFixed(2)+" pp",pp(r.reference_minus_expected_pp)]));
  const thin=byRegion.filter(r=>r.n<20);
  const activity=["expanded_ensemble","reduced_ensemble","elastic_net"].includes(method);
  $("modelIntro").innerHTML=`<p><b>${esc(t.kind)} · ${esc(t.scope)}</b></p>
    ${catchment}
    <p>Across ${fmt(model.n)} areas the selected model averaged <b>${model.mae_pp.toFixed(2)} pp</b> of absolute error. The 25-variable ${benchmark.model==="benchmark_ridge"?"ridge":"combined"} benchmark averaged ${benchmark.mae_pp.toFixed(2)} pp.</p>
    ${thin.length?`<p class="sub">Limited validation coverage · ${thin.map(r=>esc(r.remote)+" ("+fmt(r.n)+" areas)").join(", ")}. Check local evidence before drawing conclusions.</p>`:""}
    ${k==="comorbidity"?'<p class="notice">This outcome includes physical conditions. Physical health predictors overlap with what the outcome measures.</p>':""}
    ${activity?'<p class="notice">Includes service activity. Keep this comparison separate from judgements about need, funding or service effectiveness.</p>':""}
    <p class="sub">Each prediction excludes the area’s whole primary health network from training. Difference means the ${source} minus the prediction in percentage points. ${esc(t.source)}. Estimates can share inputs with the original study. Source intervals apply only to published estimates. A dash indicates unavailable or withheld evidence.</p>`;
  $("modelRows").innerHTML=researchTable(["SA2",k==="condition"?"Reported":"ABS estimate","Expected","Difference","Source quality"],descriptions.map(({a,reference,expected,quality})=>
    [a.name,pct(reference),pct(expected),expected==null?"—":pp(reference-expected),quality]));
  renderExperiments(k);
  $("downloadModel").onclick=()=>save(csvString([["sa2","area","source","period","outcome","scope","kind","reference_pct","expected_pct","difference_pp","method","source_quality","model_mae_pp","limitations"],
    ...descriptions.map(({a,reference,expected,quality})=>[a.code,a.name,t.source,t.period,t.label,t.scope,t.kind,reference,expected,expected==null?null:reference-expected,method,quality,model.mae_pp,"Experimental held-out comparison. No causal or funding inference."])]),"Research-"+k+".csv","text/csv");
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
