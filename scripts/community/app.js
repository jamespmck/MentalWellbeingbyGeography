"use strict";
const $ = id => document.getElementById(id);
const data = JSON.parse($("data").textContent);
const areas = data.areas;
const byCode = new Map(areas.map(a => [a.code, a]));
const groups = new Map();
for (const a of areas) {
  if (!groups.has(a.sa3)) groups.set(a.sa3, []);
  groups.get(a.sa3).push(a);
}
const esc = s => String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
const sorted = values => values.sort((a,b)=>a[1].localeCompare(b[1],"en-AU"));
const options = items => items.map(([k,v])=>`<option value="${esc(k)}">${esc(v)}</option>`).join("");
const label = a => `${a.name} (${a.state} ${a.code})`;
const regionLabel = a => `${a.region} (${a.state} ${a.sa3})`;
const focus = {
  Overview:["any","assistance","homeless","condition","both","carer","rent","rent_cost","bedrooms","english","vehicle","volunteer"],
  "Mental health":["any","condition","severe","youth","young_carer","rent_cost","both","alone","condition_unknown","english","volunteer"],
  Disability:["assistance","both","carer","help_child","help_adult","help_older","young_carer","assistance_unknown","condition","vehicle","english","community","volunteer"],
  Homelessness:["homeless","rent","rent_cost","mortgage_cost","bedrooms","community","public","alone","vehicle","assistance","condition"]
};
const tasks = {
  Planning:["Service planning","Which access barrier should we investigate first?", "Check referral destinations, travel time, fees and opening hours with residents. Test one change with partners and set a review date."],
  Reporting:["Community reporting","Who did the service reach this period?", "Report unique participants separately from contacts. Use the same eligibility rules, catchment and period for comparisons. Record missing responses and explain changes in coverage."],
  Funding:["Funding application","What extra capacity would the funding buy?", "Document recent eligible referrals, wait times and turn-aways. Cost staff, access supports and overheads. Distinguish funded places from people reached and specify a measurable outcome."],
  Advocacy:["Advocacy submission","What decision should change, and who can make it?", "Agree the request with people affected. Name the decision-maker, timeline and public progress measure. Ask for missing evidence and accessible feedback."]
};
const angles = {
  Overview:"Bring housing, disability and mental health partners together to check where referrals break down. Count people once across services only with an agreed, safe method.",
  "Mental health":"Check coverage outside private dwellings and for excluded communities. Ask people using peer support about affordability, continuity after discharge and time to first appointment.",
  Disability:"Invite disabled people and carers to lead an access review. Test non-digital referral options, accessible transport, communication supports and pathways outside the NDIS.",
  Homelessness:"Check recent housing exits, unmet accommodation requests and returns to homelessness with local services and people with lived experience. Include people staying temporarily with others."
};
const prompts = {
  Planning:["Service or access change","Partner, owner and review date","How residents will assess the change"],
  Reporting:["Period, unique people reached and source","Outcome, numerator, denominator and missing responses","Limitations and next action"],
  Funding:["Demand evidence, period and source","Amount, duration, itemised costs and added capacity","Outcome target, baseline and review date"],
  Advocacy:["Evidence agreed for public use","Decision-maker, requested change and deadline","How progress will be reported back"]
};
let selected = groups.get("12001").slice(), topic="Overview", purpose="Planning", example=true;
let compareRows, comparison, title, brief, measures, benchmarks, shown;
const localNotes = {};
const figures = {};
let highlights = focus[topic].slice(0,3);
let publishedRegion = false;
const tableFor = k => k==="homeless" && publishedRegion ? "5.1" : definitions[k][2];
function localMeasure(k){
  if (k==="homeless" && publishedRegion) {
    return {count:data.regions[selected[0].region].homeless,status:"Published SA3 total"};
  }
  return measure(selected,k);
}
const currentNotes = () => localNotes[purpose] ??= ["","",""];
const solo = sorted(areas.map(a=>[a.code,label(a)]));
const regions = sorted([...groups].map(([k,g])=>[k,regionLabel(g[0])]));
$("state").insertAdjacentHTML("beforeend",options([...new Set(areas.map(a=>a.state))].sort().map(s=>[s,s])));
$("compare").innerHTML = options([["state","Selected state · Census"],["all","Australia · Census"],["peers","Comparable communities"],["off","No comparison"]])
  + '<optgroup label="Regions (SA3)">'+options(regions)+'</optgroup><optgroup label="Local areas (SA2)">'+options(solo)+'</optgroup>';
function search() {
  const q=$("find").value.trim().toLowerCase(), state=$("state").value;
  const list=($("scale").value==="sa2"?solo:regions).filter(([code,name])=>
    (!state || (byCode.get(code) || groups.get(code)[0]).state===state) && name.toLowerCase().includes(q));
  $("places").innerHTML=options(list);
  $("matches").textContent=fmt(list.length)+" matches";
  $("places").selectedIndex=list.length ? 0 : -1;
  $("add").disabled=$("use").disabled=!list.length;
}
function change(next, indicative="") {
  const deduped=[...new Set(next)];
  const same=selected.length===deduped.length && selected.every(a=>deduped.includes(a));
  if (!same && ([...Object.values(localNotes),...Object.values(figures)].flat().some(Boolean) || hasServiceData() || hasPaperData())) {
    if (!confirm("Changing the catchment will clear document fields, service evidence, local notes and calculations for all purposes. Save the brief and document first if needed. Continue?")) return;
    for (const k in localNotes) delete localNotes[k];
    for (const k in figures) delete figures[k];
    resetService();
    clearPaper();
    edit();
  }
  example=false;
  territoryName=indicative;
  selected=deduped;
  $("status").textContent=next.length===selected.length?"":"Duplicate areas counted once.";
  if(selected.length) {
    $("housingType").value="regions";
    housingList();
    $("housing").value=selected[0].region;
    $("network").value=selected[0].phn;
    $("serviceRegion").value=selected[0].sa3;
    regional();
  }
  render();
}
function pick(add) {
  const code=$("places").value;
  if(code) change([...(add && !example ? selected : []),...(groups.get(code) || [byCode.get(code)])]);
}
$("use").onclick=()=>pick(false);
$("add").onclick=()=>pick(true);
$("places").ondblclick=()=>pick(false);
$("clear").onclick=()=>change([]);
$("load").onclick=()=>{
  const ids=$("codes").value.trim().split(/[,;\s]+/).filter(Boolean);
  const bad=ids.filter(k=>!byCode.has(k));
  if(!ids.length || bad.length) {
    $("status").textContent=bad.length?"Unknown SA2 code(s) "+bad.slice(0,5).join(", "):"Enter at least one SA2 code.";
    return;
  }
  change(ids.map(k=>byCode.get(k)));
};
$("find").oninput=$("state").onchange=$("scale").onchange=search;
$("find").onkeydown=e=>{if(e.key==="Enter") pick(false)};
$("compare").onchange=render;
$("print").onclick=()=>window.print();
function switches(id,items,active,fn) {
  $(id).replaceChildren(...Object.keys(items).map(k=>{
    const b=document.createElement("button");
    b.textContent=k;
    b.setAttribute("aria-pressed",k===active);
    b.onclick=()=>{fn(k);render();[...$(id).children].find(el=>el.textContent===k).focus({preventScroll:true})};
    return b;
  }));
}
function compare() {
  const v=$("compare").value;
  const state=selected[0].state;
  const cross=selected.some(a=>a.state!==state);
  $("compare").options[0].disabled=cross;
  if (cross && v==="state") { $("compare").value="all";return compare(); }
  if(v==="peers"){
    compareRows=peerRows;
    comparison="Matched "+peerType+"s ("+peers.length+")";
    $("compNote").textContent=peerDescription;
    return;
  }
  const wide=v==="all" || v==="state";
  compareRows= v==="off"?[]:v==="state"?areas.filter(a=>a.state===state):v==="all"?areas:groups.get(v)||[byCode.get(v)];
  comparison=wide?(v==="all"?"Australia":state)+" geographic SA2s":$("compare").selectedOptions[0].textContent;
  $("compNote").textContent=wide?"Weighted by each Census table base across geographic SA2s, including your area. Housing benchmarks use only SA2s with both counts available. No model benchmark.":compareRows.some(a=>selected.includes(a))?"The comparison overlaps your selection.":"";
}
function info(m) {
  if (m.error==null) return m.status;
  return `95% CI ${pct(m.low)}–${pct(m.high)} · RRMSE ${pct(m.error)} · ${m.status}`;
}
function scope(key) {
  const [,type,tab,,unit]=definitions[key];
  return type==="model"?"people aged 16–85 in scope":unit;
}
function reference(key) {
  return sources[definitions[key][1]][0]+", "+tableFor(key);
}
function diff(a,b) {
  if(a.rate==null || b?.rate==null) return "";
  const d=Number((a.rate-b.rate).toFixed(1));
  return (d>0?"+":"")+d.toFixed(1)+" pp";
}
function metricRow(k) {
  const m=measures[k], b=benchmarks[k], [name,type]=definitions[k], tab=tableFor(k);
  const base=m.den==null?scope(k):"of "+fmt(m.den)+" "+scope(k);
  const bars=m.rate==null?"":`<div class="track" aria-hidden="true"><i style="width:${m.rate}%"></i>${b?.rate!=null?`<em style="left:${b.rate}%"></em>`:""}</div>`;
  return `<tr><th scope="row">${name}<small>${period(k)} · ${type==="model"?"ABS model":tab}</small></th>
  <td class="num" data-label="Count">${fmt(m.count)}<small>${m.count==null?"":base}</small></td>
  <td class="num" data-label="Share">${pct(m.rate)}${bars}<small>${info(m)}</small></td>
  ${compareRows.length?`<td data-label="Reference">${pct(b?.rate)}<small>${diff(m,b)}</small>${b?.coverage?"<small>"+b.coverage+"</small>":""}${b?.error!=null?"<small>"+info(b)+"</small>":b && b.rate==null && definitions[k][1]==="model"?"<small>"+b.status+"</small>":""}</td>`:""}</tr>`;
}
function render(){
  $("feedback").textContent="";
  const a=selected[0];
  document.querySelectorAll('a[href="#brief"]').forEach(el=>el.hidden=!a);
  $("selected").textContent=fmt(selected.length)+(selected.length===1?" SA2 selected":" SA2s selected");
  $("chips").innerHTML=selected.map(r=>`<button class="chip" data-id="${r.code}" aria-label="Remove ${esc(label(r))}">${esc(r.name)} ×</button>`).join("");
  $("chips").querySelectorAll("button").forEach(b=>b.onclick=()=>change(selected.filter(r=>r.code!==b.dataset.id)));
  $("sample").textContent=example?"Example catchment · Canada Bay SA3. View or add a place to replace the example.":"";
  for(const id of ["brief","facts","focus","summary","print","workspaceTools","papers"]) $(id).style.display=a?"":"none";
  document.querySelector(".quicklinks").hidden=!a;
  if(!a) {
    brief=""; paper=[];
    for(const id of ["draft","written","preview","accessStatus","dashboard","result","calculator"]) $(id).replaceChildren();
    $("title").textContent="Choose a place to begin";
    $("scope").textContent=$("context").textContent=$("compNote").textContent="";
    $("compare").options[0].disabled=false;
    return;
  }
  updatePeers();
  compare();
  const isRegion=selected.length===groups.get(a.sa3).length && selected.every(r=>r.sa3===a.sa3);
  publishedRegion=isRegion && selected.length>1;
  title=selected.length===1?label(a):isRegion?regionLabel(a):"Custom catchment · "+selected.length+" SA2s";
  if(territoryName) title=territoryName+" · indicative whole SA2s";
  $("title").textContent=title;
  $("scope").textContent=selected.length===1?"Local profile · SA2":isRegion?"Regional profile · SA3":"Combined local profile";
  const pop=measure(selected,"erp2025"), prev=measure(selected,"erp2021");
  const growth=prev.count>=100 && pop.count!=null?(pop.count/prev.count-1)*100:null;
  const trend=growth==null?"":" ("+(growth>0?"+":"")+pct(growth)+" since 2021)";
  const location=selected.length>1?selected.length+" whole SA2s":a.region+" SA3 · "+a.remote+" · "+a.lga+" LGA ("+pct(100*a.land_share)+" of land) · "+a.network+" PHN"+(a.phn_ratio<1?" (split)":"");
  $("context").textContent=location+" · "+(pop.count==null?"2025 population incomplete":fmt(pop.count)+" estimated residents in 2025"+trend);
  switches("focus",focus,topic,k=>{if(topic!==k) highlights=focus[k].slice(0,3); topic=k});
  switches("modes",tasks,purpose,k=>{purpose=k;edit()});
  shown=[...focus[topic],"population","erp2021","erp2025"];
  measures={}; benchmarks={};
  for (const k of shown) {
    measures[k]=localMeasure(k);
    if(compareRows.length && (definitions[k][3] || (definitions[k][1]==="model" && !["state","all"].includes($("compare").value)))) benchmarks[k]=referenceMeasure(compareRows,k,["state","all"].includes($("compare").value));
  }
  $("summary").innerHTML=shown.slice(0,3).map(k=>{
    const m=measures[k];
    return `<div class="card"><b>${definitions[k][0]}</b><strong>${fmt(m.count)}</strong>
      <small>${m.rate==null?m.count==null?m.status:k==="homeless"?"People counted on Census night":m.status:pct(m.rate)+" of "+scope(k)}</small>
      ${m.error==null?"":`<small>${info(m)}</small>`}
      <small class="period">${definitions[k][1]==="model"?"ABS model · ":"Census · "}${period(k)}</small></div>`;
  }).join("");
  const compareHelp=compareRows.length?`<p>Reference: <b>${esc(comparison)}</b>. Bars show shares from 0 to 100%. Orange marks show the reference. Differences in percentage points (pp) are descriptive. ${esc($("compNote").textContent)}</p>`:"";
  $("facts").innerHTML=`<div class="matrix"><h3>${topic} evidence</h3>${compareHelp}
    ${shown.includes("any")?`<p class="sub">${modelNote}</p>`:""}
    ${shown.includes("homeless")?`<p class="sub">${homeNote}</p>`:""}
    <table><thead><tr><th scope="col">Indicator</th><th scope="col">Count &amp; base</th><th scope="col">Share &amp; quality</th>${compareRows.length?"<th scope='col'>Reference</th>":""}</tr></thead>
    <tbody>${shown.map(metricRow).join("")}</tbody></table>
    <div class="sub">— means unavailable, withheld or inapplicable. ${censusNote} CI is the confidence interval. RRMSE is relative root mean square error.</div>
    <details><summary>Definitions and coverage</summary>${shown.map(k=>`<p><b>${definitions[k][0]}</b> · ${definitions[k][5]}<br><small>${reference(k)}</small></p>`).join("")}</details>
    </div>`;
  updateTools();
  chooseIndicators();
  calculator();
  draft();
}
function chooseIndicators(){
  $("indicators").innerHTML=highlights.map((k,i)=>`<label>Indicator ${i+1}<select>${options(shown.filter(j=>j===k||!highlights.includes(j)).map(j=>[j,definitions[j][0]]))}</select></label>`).join("");
  $("indicators").querySelectorAll("select").forEach((s,i)=>{
    s.value=highlights[i];
    s.onchange=()=>{highlights[i]=s.value;chooseIndicators();$("indicators").querySelectorAll("select")[i].focus();draft()};
  });
}
const inputs={
  Funding:["Fixed costs ($)","Cost per additional place ($)","Additional places"],
  Reporting:["Participants eligible for follow-up","Participants with follow-up data","Participants meeting outcome at follow-up"],
  Planning:["Staff hours available per week","Hours per session including travel and admin","Operating weeks"]
};
function calculator(){
  $("calculator").innerHTML="";
  if(!inputs[purpose]) return;
  const values=figures[purpose]??=["","",""];
  $("calculator").innerHTML=`<h4>${purpose==="Funding"?"Cost a proposal":purpose==="Planning"?"Estimate session capacity":"Report follow-up outcomes"}</h4>
    <p class="sub">Optional. Use your organisation’s own figures for one period. Explain assumptions in your notes. Avoid identifiable small groups.</p>
    <div class="fields">${inputs[purpose].map(label=>`<label>${label}<input type="number" min="0" step="any"></label>`).join("")}</div>`;
  $("calculator").querySelectorAll("input").forEach((el,i)=>{
    el.value=values[i];
    el.oninput=()=>{values[i]=el.value;draft()};
  });
}
function calculate(purposeOverride=purpose){
  const purpose=purposeOverride;
  const vals=figures[purpose];
  if (!vals || vals.every(v=>!v)) return "";
  const [x,y,z]=vals.map(Number);
  if (vals.some(v=>v===""|| !Number.isFinite(+v)||+v<0||+v>1e10) || !Number.isInteger(z)) return null;
  if (purpose==="Reporting"){
    if (!x||!y||y>x||z>y||![x,y].every(Number.isInteger)) return null;
    return `Organisation data · ${fmt(y)} of ${fmt(x)} eligible participants had follow-up data (${pct(100*y/x)}). ${fmt(z)} of ${fmt(y)} observed participants met the outcome (${pct(100*z/y)}). Outcomes for ${fmt(x-y)} are unknown. This alone cannot show program impact.`;
  }
  if (!z) return null;
  if (purpose==="Planning"){
    if (!y || !x) return null;
    return `Planning scenario · ${fmt(x)} hours per week at ${fmt(y)} hours per session allow ${fmt(Math.floor(x/y))} whole sessions per week, or ${fmt(Math.floor(x/y)*z)} sessions over ${fmt(z)} weeks. Repeat visits reduce the number of distinct people served.`;
  }
  const dollars=n=>n.toLocaleString("en-AU",{style:"currency",currency:"AUD"});
  return `Proposed budget · ${dollars(x)} fixed plus ${dollars(y)} × ${fmt(z)} additional places = ${dollars(x+y*z)} total (${dollars(x/z+y)} per place). Based on organisation assumptions.`;
}

const serviceFields=["serviceSource","requests","unserved","accessNote","cohort","eligibleGroup","servedGroup","eligibleOthers","servedOthers"];
const hasServiceData=()=>serviceFields.some(id=>$(id).value.trim());
function resetService(){
  serviceFields.forEach(id=>$(id).value="");
  $("release").checked=false;
}
function serviceEvidence(){
  if(!hasServiceData()) return "";
  const [source,total,refused,note,group,...entries]=serviceFields.map(id=>$(id).value.trim());
  const validCount=v=>v!=="" && Number.isSafeInteger(Number(v)) && Number(v)>=0;
  let reach="";
  if(group || entries.some(Boolean)){
    const [a,b,c,d]=entries.map(Number);
    if(!group || !entries.every(validCount) || !a || !c || b>a || d>c) return null;
    const gap=diff({rate:100*b/a},{rate:100*d/c});
    reach=group+" · "+fmt(b)+" of "+fmt(a)+" eligible people started ("+pct(100*b/a)+") compared with "+fmt(d)+" of "+fmt(c)+" others with known status ("+pct(100*d/c)+"). Difference "+gap+" (percentage points). Review missing responses and barriers with the group. The figures cannot explain the difference.";
  }
  if(!source || ((total || refused) && (!validCount(total) || !validCount(refused) || +total<1 || +refused>+total)) || (!total && !note && !reach)) return null;
  if(!$("release").checked) return null;
  const figure=total?`The service could not accommodate ${fmt(+refused)} of ${fmt(+total)} eligible requests (${pct(100*refused/total)}). These are requests to this service. A person may make several requests.`:"";
  return ["Local service evidence · "+source,figure,reach,note].filter(Boolean).join("\n");
}
serviceFields.forEach(id=>$(id).oninput=()=>{$("release").checked=false;draft()});
$("release").onchange=draft;
$("clearAccess").onclick=()=>{resetService();draft()};
function edit(){
  $("notes").innerHTML=prompts[purpose].map((p,i)=>`<label>${p}<textarea rows="2" maxlength="1800">${esc(currentNotes()[i])}</textarea></label>`).join("");
  $("notes").querySelectorAll("textarea").forEach((t,i)=>t.oninput=()=>{currentNotes()[i]=t.value;draft()});
}
$("erase").onclick=()=>{delete localNotes[purpose];edit();draft()};
function draft(){
  if(!selected.length) return;
  const [heading,question,action]=tasks[purpose];
  $("briefTitle").textContent=heading+" · "+topic;
  const evidence=highlights;
  const lines=evidence.map(k=>{
    const m=measures[k], [name,type]=definitions[k], tab=tableFor(k);
    const tag=type==="model"?"ABS model":["housing","erp"].includes(type)?"ABS Data by region":type==="home"?"ABS table "+tab:"Census "+tab;
    const start=`${name} (${period(k)}, ${tag})`;
    if(m.count==null) return start+" — "+m.status+".";
    const quantity=m.den==null?fmt(m.count)+" "+scope(k):fmt(m.count)+" of "+fmt(m.den)+" "+scope(k);
    const quality=m.error!=null?" ("+info(m)+")":m.den!=null && m.rate==null?" ("+m.status+")":"";
    const b=benchmarks[k];
    const versus=diff(m,b)?` The corresponding share for ${comparison} was ${pct(b.rate)}${b.coverage?" ("+b.coverage+")":""}${b.error!=null?" ("+info(b)+")":""} (${diff(m,b)} local difference).`:"";
    return `${start} — ${quantity}${m.rate==null?"":", "+pct(m.rate)}${quality}.${versus}`;
  });
  const notes=[...new Set(evidence.map(k=>definitions[k][1]==="model"?modelNote:definitions[k][5]))];
  const refs=[...new Set(evidence.map(k=>definitions[k][1]))].map(k=>sources[k].join(" · "));
  const context=[censusNote,...notes,"These historical figures cannot establish unmet demand, a funding shortfall or program impact."];
  if(territoryName) context.push("Indicative catchment based on dominant SA2 links. Verify split areas against official boundaries.");
  if(evidence.includes("severe") && !evidence.includes("any")) context.push("Severe cases are a subset of any 12-month disorder.");
  if (selected.length>1) context.push("Combined whole SA2s. Census counts are sums of adjusted local cells. Published regional totals can differ."+(publishedRegion && evidence.includes("homeless")?" Homelessness uses the published SA3 total.":""));
  if(evidence.some(k=>definitions[k][1]==="model")) context.push("CI = confidence interval. RRMSE = relative root mean square error.");
  if(lines.some(l=>l.includes("local difference"))) context.push("pp = percentage points. Differences are descriptive. "+$("compNote").textContent);
  $("draft").textContent=lines.join("\n\n");
  $("draft").insertAdjacentHTML("beforeend",'<div class="sub">'+esc(context.join(" "))+'</div>');
  $("feedback").textContent="";
  $("prompts").innerHTML=`<b>${question}</b><p>${action}</p>${angles[topic]}`;
  const written=currentNotes().map((n,i)=>n.trim()?prompts[purpose][i]+" — "+n.trim():"").filter(Boolean).join("\n");
  $("written").textContent=written;
  const calculation=calculate();
  const service=serviceEvidence();
  $("accessStatus").textContent=service??"Service evidence excluded. Check the source, period, counts and permission to share.";
  $("accessStatus").classList.toggle("noprint",service==null);
  $("result").textContent=calculation??"Check all three entries and the denominators. Incomplete or invalid figures are excluded from exports.";
  renderPaper(lines,context,refs);
  brief=[$("briefTitle").textContent+(example?" (example)":""), title, "2021 SA2s · "+selected.map(label).join(", "),
    ...lines,...context, "Discussion · "+question, action, angles[topic], calculation, service, written,
    "Sources · Good Measure · Mental Wellbeing by Geography, December 2026", ...refs].filter(Boolean).join("\n\n");
}
function save(text,name,mime="text/plain"){
  const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([text],{type:mime+";charset=utf-8"}));
  a.download=name;
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),2000);
}
$("txt").onclick=()=>save(brief,"Brief-"+selected[0].code+"-"+purpose+".txt");
$("copy").onclick=async()=>{
  try {
    await navigator.clipboard.writeText(brief);
    $("feedback").textContent="Brief copied, including sources and limitations.";
  }catch{
    const t=document.createElement("textarea");
    t.value=brief;t.rows=6;t.readOnly=true;t.setAttribute("aria-label","Brief to copy");
    $("feedback").textContent="Select Copy in your browser or press Ctrl/Cmd+C.";
    $("feedback").append(t);t.select();
  }
};
$("csv").onclick=()=>{
  const records=[["geography","SA2_codes_2021","indicator","period","count","base","base_unit","share_pct","lower_95_pct","upper_95_pct","rrmse_pct","status","reference","reference_count","reference_base","reference_pct","reference_lower_95_pct","reference_upper_95_pct","reference_rrmse_pct","reference_status","difference_pp","definition","source","url","limitations"]];
  function add(name,rows,compare){
    for(const k of shown){
      const [indicator,type,,,,note]=definitions[k], m=compare?measures[k]:measure(rows,k), b=compare?benchmarks[k]:null;
      records.push([name,rows.map(a=>a.code).join(" "),indicator,period(k),m.count,m.den,scope(k),m.rate,m.low,m.high,m.error,m.status,
        b?comparison:"",b?.count,b?.den,b?.rate,b?.low,b?.high,b?.error,b?.status,b?.rate!=null && m.rate!=null?m.rate-b.rate:null,note,!compare && k==="homeless"?sources.home[0]+", 5.3":reference(k),sources[type][1],
        (["census","home","housing"].includes(type)?censusNote:"")+ (compare?" "+$("compNote").textContent:"")]);
    }
  }
  add(title,selected,true);
  if(selected.length>1) for(const a of selected) add(label(a),[a],false);
  save(csvString(records),"Evidence-"+selected[0].code+"-"+topic+".csv","text/csv");
};
const groupsHome={
  homeless:"All people experiencing homelessness", improvised:"Improvised dwellings, tents or sleeping out",
  supported:"Supported accommodation for people experiencing homelessness",
  temporary_household:"Staying temporarily with other households", boarding:"Boarding houses",
  temporary_lodging:"Other temporary lodgings", severe_crowding:"Severely crowded dwellings"
};
let regionalRows;
function housingList(){
  $("housing").innerHTML=options(sorted(Object.keys(data[$("housingType").value]).map(k=>[k,k])));
}
const ndisList=sorted(Object.values(data.ndis).map(n=>[n.code_2016,n.name+" · "+n.state+" · "+n.level+" "+n.code_2016]));
function searchNdis(){
  const query=$("ndisFind").value.trim().toLowerCase();
  const list=ndisList.filter(([,s])=>s.toLowerCase().includes(query));
  $("ndis").innerHTML=options([["",list.length?"Select a 2016 area ("+list.length+" matches)":"No matches"],...list]);
  if(query && list.length===1) $("ndis").selectedIndex=1;
  regional();
}
function regional(){
  const kind=$("housingType").value, place=$("housing").value, home=data[kind][place];
  const net=data.networks[$("network").value];
  const table=kind==="regions"?"5.1":"6.1", geog=home.sa3?"SA3 "+home.sa3:"LGA";
  regionalRows=[["geography","name","period","measure","value","source","url","limitations"]];
  regionalExtras();
  const n=data.ndis[$("ndis").value];
  const warning="These counts describe participation in the NDIS. They cannot measure disability prevalence, unmet need or eligibility. Boundaries can differ from 2021 even where names match. <11 means fewer than 11. A dash means no published row.";
  $("ndisData").textContent=warning;
  if(n){
    const values=[2026,2025].map(y=>{
      const value=n["sep"+y];
      regionalRows.push([n.level+" 2016 "+n.code_2016,n.name+" ("+n.state+")","30 Sep "+y,"NDIS participants",value,...sources.ndis,warning]);
      return "<tr><th scope='row'>30 Sep "+y+"</th><td>"+esc(fmt(value))+"</td></tr>";
    }).join("");
    $("ndisData").innerHTML=`<p class="sub">${esc(warning)}</p><table><thead><tr><th>Report date</th><th>Participants</th></tr></thead><tbody>${values}</tbody></table>`;
  }
  const housing=Object.keys(groupsHome).map(k=>{
    regionalRows.push([geog,place,"2021",groupsHome[k]+" (people)",home[k],sources.home[0]+" table "+table,sources.home[1],homeNote+" "+censusNote]);
    return `<tr><th scope="row">${groupsHome[k]}</th><td>${fmt(home[k])}</td></tr>`;
  }).join("");
  $("housingData").innerHTML=`<h4>${esc(place)} · ${geog}</h4>
    <p class="sub">ABS 2021 · Table ${table}. ${homeNote} Adjusted categories may differ from the published total.</p>
    <table><thead><tr><th>Housing circumstances</th><th>People</th></tr></thead><tbody>${housing}</tbody></table>`;
  const note="All providers, Medicare mental health items only, per 1,000 population. One patient can receive several services. Service use reflects access as well as need. Do not subtract these rates from local prevalence.";
  const years=Array.from({length:10},(_,i)=>{
    const y=2015+i, fy=y+"–"+String(y+1).slice(2);
    for(const k of ["patient","service"]) regionalRows.push([net.phn,net.name,fy,k+" rate per 1,000",net[k+y],...sources.medicare,note]);
    return `<tr><th scope="row">${fy}</th><td>${fmt(net["patient"+y])}</td><td>${fmt(net["service"+y])}</td></tr>`;
  });
  $("networkData").innerHTML=`<h4>${esc(net.name)} · ${net.phn}</h4><p class="sub">AIHW · ${note}</p>
    <div class="scroll"><table><thead><tr><th>Year</th><th>Patients / 1,000</th><th>Services / 1,000</th></tr></thead><tbody>${years.reverse().join("")}</tbody></table></div>`;
}
$("housingType").onchange=()=>{housingList();regional()};
$("ndisFind").oninput=searchNdis;
$("ndis").onchange=regional;
$("housing").onchange=$("network").onchange=regional;
$("regionCsv").onclick=()=>save(csvString(regionalRows),"Regional-evidence.csv","text/csv");
$("network").innerHTML=options(sorted(Object.values(data.networks).map(n=>[n.phn,n.name+" · "+n.phn])));
$("methods").innerHTML=`<p>${censusNote} ${homeNote}</p>
<p>${modelNote} A missing estimate is a gap in evidence. Seek community-led data, especially where coverage is incomplete.</p>
<p>Good Measure withholds shares for Census bases under 100, and model figures for bases under 100 or ABS ** flags. A model error of 25–50% calls for caution. No total is shown for an incomplete indicator. Attribute whole-area results only to the areas included.</p>
<p>Combined shares use summed counts divided by summed bases. Model intervals follow the ABS workbook method for independent areas. They describe uncertainty in a model. Avoid rankings or claims of significant differences. Population growth uses the two resident estimates only.</p>
<ul>${Object.values(sources).map(([name,url])=>`<li><a target="_blank" rel="noopener" href="${url}">${name}</a></li>`).join("")}</ul>
<p class="printonly" id="printAreas"></p>`;
window.onbeforeprint=()=>{$("printAreas").textContent="2021 SA2s · "+selected.map(label).join(", ")};
/*PORTFOLIO*/
/*RESEARCH*/
/*ATLAS*/
/*PAPERS*/
search();
housingList();
$("housing").value=selected[0].region;
$("network").value=selected[0].phn;
searchNdis();
edit();
render();
