// Regional rates stay at source geography in every view and export.
const serviceNames={admitted:"Hospitalisations",contacts:"Community care contacts",ed:"Emergency presentations",
  patients:"Medicare patients",visits:"Medicare services",recipients:"Prescription recipients",scripts:"Prescriptions dispensed"};
const serviceNote="AIHW mental health activity per 10,000 population in the entire SA3, 2021–22. Contacts and events can repeat. Service use reflects access as well as need. n.p means unpublished. A dash means no record.";
const districtNote="NDIA psychosocial disability group, all ages and supports, 30 September 2026. A < value is an upper bound. Providers may work in several districts. Counts cannot establish availability, waiting times or disability prevalence.";
$("serviceRegion").innerHTML=options(regions);
$("serviceRegion").value=selected[0].sa3;
$("district").innerHTML=options([["","Select a district"],...Object.keys(data.districts).map(d=>[d,d])]);
let regionalText=[];
function regionalExtras(){
  regionalText=[];
  const s=data.services[$("serviceRegion").value], d=data.districts[$("district").value];
  const name=s.region+" SA3 "+s.sa3;
  regionalText.push(name+" · "+serviceNote);
  const body=Object.entries(serviceNames).map(([k,what])=>{
    regionalRows.push(["SA3 "+s.sa3,s.region,s.year,what+" per 10,000",s[k],...sources.services,serviceNote]);
    regionalText.push(what+" · "+fmt(s[k])+" per 10,000");
    return `<tr><th scope="row">${what}</th><td>${fmt(s[k])}</td></tr>`;
  });
  $("serviceData").innerHTML=`<p class="sub">${serviceNote}</p><table><thead><tr><th>${esc(name)}</th><th>Rate / 10,000</th></tr></thead><tbody>${body.join("")}</tbody></table>`;
  $("districtData").textContent=districtNote;
  if(d){
    regionalText.push(d.district+" service district · "+districtNote);
    for(const k of ["participants","providers"]){
      const what=k==="participants"?"Active participants":"Active providers";
      regionalRows.push(["NDIS service district",d.district,d.quarter_end,what+" · psychosocial disability",d[k],...sources[k],districtNote]);
      regionalText.push(what+" · "+fmt(d[k]));
      const line=document.createElement("p");
      line.textContent=regionalText.at(-1);
      $("districtData").append(line);
    }
  }
}
$("serviceRegion").onchange=$("district").onchange=()=>{regional();draft()};

let territoryName="";
const territories=new Map();
for(const a of areas){
  for(const name of [a.lga+" · "+a.state+" LGA",a.network+" · "+a.phn]){
    if(!territories.has(name)) territories.set(name,[]);
    territories.get(name).push(a);
  }
}
$("territory").innerHTML=options(sorted([...territories.keys()].map(n=>[n,n])));
$("territoryUse").onclick=()=>change(territories.get($("territory").value),$("territory").value);

const pools={SA2:areas.map(r=>peerProfile([r])),SA3:[...groups.values()].map(peerProfile)};
let peerType, peers, peerRows, peerDescription;
function updatePeers(){
  peerType=selected.length===1?"SA2":"SA3";
  const strict=$("matchRule").value==="irsd", p=peerProfile(selected);
  peers=findPeers(selected,pools[peerType],strict);
  peerRows=peers.length>=3 ? peers.flatMap(q=>q.rows) : [];
  const criteria=`${peerType}s with 0.5–2 times the 2021 Census population (minimum 100), the same remoteness class for at least 70% of residents and no overlap with the selection. Up to eight nearest population ratios on a log scale. ${strict?"Median SA2 disadvantage decile must be within one decile (ABS IRSD, 1 most disadvantaged, resident weighted, at least 90% coverage). ":""}Shares pool counts and bases. Age mix and services may differ.`;
  const describe=q=>fmt(q.population)+" residents · "+(q.remote||"mixed remoteness")+" · IRSD "+(q.median||"unavailable");
  const names=peers.map(q=>peerType==="SA2"?label(q.rows[0]):regionLabel(q.rows[0]));
  peerDescription=peerRows.length ? criteria+" Peers include "+names.join(", ")+"."
    : "Fewer than three qualifying peers. No benchmark shown. "+criteria;
  $("peerNotes").innerHTML=`<p><b>${esc(describe(p))}</b></p><p class="sub">${esc(criteria)}</p>
    <details><summary>${peers.length} matching ${peerType}s · view places and populations</summary><ul>${peers.map((q,i)=>`<li>${esc(names[i])}<small> · ${esc(describe(q))}</small></li>`).join("")}</ul></details>
    ${peerRows.length?"":'<p class="notice">At least three matches are needed. Try a smaller area or a broader matching rule.</p>'}`;
  $("usePeers").disabled=!peerRows.length;
}
$("matchRule").onchange=render;
$("usePeers").onclick=()=>{$("compare").value="peers";render();$("facts").scrollIntoView()};
const pins=[];
const signature=rows=>rows.map(a=>a.code).sort().join(",");
function pinArea(rows,name,indicative=""){
  if(pins.length>=4 || pins.some(p=>signature(p.rows)===signature(rows))) return;
  pins.push({rows:rows.slice(),name,indicative});
  updateTools();
}
$("pin").onclick=()=>pinArea(selected,title,territoryName);
function sideMeasure(rows,k){
  const a=rows[0];
  if(k==="homeless" && rows.length>1 && rows.length===groups.get(a.sa3).length && rows.every(x=>x.sa3===a.sa3))
    return {count:data.regions[a.region].homeless,status:"Published SA3 total"};
  return measure(rows,k);
}
let comparisonCsv;
function comparisonGrid(){
  const current=signature(selected);
  $("pin").disabled=pins.length>=4||pins.some(p=>signature(p.rows)===current);
  $("pins").innerHTML=pins.map((p,i)=>`<div class="spread"><button class="link" data-view="${i}">${esc(p.name)}</button><button class="outline" data-remove="${i}">Unpin ${i+1}</button></div>`).join("");
  $("pins").querySelectorAll("[data-view]").forEach(b=>b.onclick=()=>{
    const p=pins[b.dataset.view];change(p.rows,p.indicative);
  });
  $("pins").querySelectorAll("[data-remove]").forEach(b=>b.onclick=()=>{pins.splice(+b.dataset.remove,1);updateTools()});
  const cols=[{rows:selected,name:title},...pins.map((p,i)=>({...p,name:"Pin "+(i+1)+" · "+p.name})).filter(p=>signature(p.rows)!==current)];
  if(peerRows.length) cols.push({name:"Pooled peers · "+peers.length+" "+peerType+"s",rows:peerRows,peer:true});
  const all=cols.flatMap(c=>c.rows);
  const overlap=all.length!==new Set(all).size;
  const warning=overlap?"Some columns share areas. Do not combine them or treat them as independent.":"";
  $("overlap").textContent=warning;
  comparisonCsv=[["place","sa2_codes","indicator","year","count","base","unit","percent","lower95","upper95","rrmse_pct","quality","source","url","definition","comparison_method","overlap"]];
  for(const c of cols){
    comparisonCsv.push([c.name,signature(c.rows),"Population change","2021–25",measure(c.rows,"erp2025").count,
      measure(c.rows,"erp2021").count,"estimated residents",growth(c.rows),null,null,null,
      growth(c.rows)==null?"Incomplete or base under 100":"Estimated population change",...sources.erp,
      "Percentage change relative to 2021. Count is the 2025 population.",c.peer?peerDescription:"",warning]);
  }
  const body=shown.map(k=>{
    const [name,type,tab,,,note]=definitions[k];
    return `<tr><th scope="row">${name}<small>${period(k)} · ${scope(k)}</small></th>${cols.map(c=>{
      if(c.peer && !definitions[k][3] && type!=="model") return "<td>—</td>";
      const m=sideMeasure(c.rows,k);
      const src=sources[type][0]+" · "+(m.status==="Published SA3 total"?"5.1":tab);
      comparisonCsv.push([c.name,signature(c.rows),name,period(k),m.count,m.den,scope(k),m.rate,m.low,m.high,m.error,m.status,src,sources[type][1],note,c.peer?peerDescription:"",warning]);
      return `<td><b>${m.rate!=null?pct(m.rate):fmt(m.count)}</b><small>${m.den!=null?fmt(m.count)+" / "+fmt(m.den):""} ${info(m)}</small></td>`;
    }).join("")}</tr>`;
  });
  $("comparisonTable").innerHTML=`<table><thead><tr><th>${topic}</th>${cols.map(c=>`<th scope="col">${esc(c.name)}</th>`).join("")}</tr></thead><tbody>
    <tr><th>Population change<small>ABS ERP 2021–25</small></th>${cols.map(c=>`<td>${pct(growth(c.rows))}</td>`).join("")}</tr>${body.join("")}</tbody></table>`;
}
$("compareCsv").onclick=()=>save(csvString(comparisonCsv),"Catchment-comparison.csv","text/csv");
let view="Map";
function updateTools(){
  switches("views",{"Map":1,"Compare areas":1,"Executive dashboard":1,...(data.research?.discovery?{"Wellbeing & investment":1}:{}),"Table only":1},view,v=>view=v);
  $("mapPanel").hidden=view!=="Map";
  $("comparePanel").hidden=view!=="Compare areas";
  $("execPanel").hidden=view!=="Executive dashboard";
  $("researchPanel").hidden=view!=="Wellbeing & investment";
  if(view==="Wellbeing & investment") renderResearch();
  comparisonGrid();
  if(view==="Map") drawMap();
}

// Offline choropleth. Class breaks are fixed across views, independent of selection.
const map=$("atlas"), palette=["#dceff4","#98d5da","#49abae","#216d89","#123954","#c8cace"];
const layers={
  ...(data.research?{distress:[8,12,16,20]}:{}), any:[10,15,20,25], severe:[2,3,4,5], condition:[5,10,15,20], assistance:[3,5,7,9],
  both:[15,25,35,45], carer:[5,10,15,20], young_carer:[5,10,15,20],
  homeless:[10,25,50,100], rent_cost:[15,25,35,45], mortgage_cost:[10,20,30,40],
  bedrooms:[2,5,10,15], vehicle:[5,10,20,30], english:[2,5,10,20],
  growth:[-5,0,5,10], ed:[50,100,150,200], contacts:[500,1000,2000,4000], admitted:[50,100,200,400],
  phn:[75,90,105,120], quality:[], severeQuality:[]
};
const names={distress:"High or very high distress · K10 · adults · 2022",growth:"Resident population change · 2021–25",phn:"Medicare patients · PHN · 2024–25",
  quality:"Any disorder · model quality",severeQuality:"Severe disorder · model quality"};
const qualityColours=["#26777e","#ffc15b","#91510c","#73658e","#c8cace"];
const qualityLabels=["Available","Caution","Withheld","Excluded","Missing"];
const layerTitle=k=>names[k]||(serviceNames[k]?serviceNames[k]+" · SA3 · 2021–22":definitions[k][0]+" · "+period(k));
$("layer").innerHTML=options(Object.keys(layers).map(k=>[k,layerTitle(k)]));
$("inspect").innerHTML=options(solo);
map.innerHTML=areas.map(a=>`<path data-code="${a.code}" d="${data.paths[a.code][4]}" vector-effect="non-scaling-stroke" stroke-linejoin="round"/>`).join("");
const shapes=new Map([...map.children].map(p=>[p.dataset.code,p]));
let frame, mapSelection, keyLabels, colours, mapCaption, inspected, paintedLayer;
const isQuality=k=>k==="quality"||k==="severeQuality";
function lookup(a,k){
  if(k==="distress"){
    const d=data.research.k10[a.code];
    return [d.distress_pct,k10Description(d)];
  }
  if(k==="growth") return [growth([a]),"ABS estimated residents · change from 2021 to 2025. Requires a 2021 base of 100 and both estimates."];
  if(k==="phn") return [data.networks[a.phn].patient2024,a.network+" · "+a.phn+(a.phn_ratio<1?" · split SA2":"")+" · Whole PHN rate per 1,000"];
  if(serviceNames[k]){
    const v=data.services[a.sa3][k];
    return [typeof v==="number"?v:null,regionLabel(a)+" · "+(v==="n.p"?"unpublished":"whole SA3 rate per 10,000")];
  }
  if(isQuality(k)){
    const status=a[k==="quality"?"any":"severe"][0];
    return [{available:0,caution:1,unreliable:2,small:2,excluded:3,missing:4}[status],modelStatus[status]];
  }
  const m=measure([a],k);
  return [k==="homeless"?m.count:m.rate,(m.den!=null?fmt(m.count)+" / "+fmt(m.den)+" "+scope(k)+" · ":"")+info(m)];
}
function mapUnit(k){
  return k==="homeless"?"people":k==="phn"?"per 1,000":serviceNames[k]?"per 10,000":isQuality(k)?"":"%";
}
function paint(){
  const k=paintedLayer=$("layer").value, breaks=layers[k];
  colours=isQuality(k)?qualityColours:palette;
  keyLabels=isQuality(k)?qualityLabels:["< "+breaks[0],...breaks.slice(1).map((b,i)=>breaks[i]+" to < "+b),"≥ "+breaks.at(-1),"No usable value"];
  $("legend").innerHTML=`<b>${mapUnit(k)}</b>`+keyLabels.map((l,i)=>`<span><i style="background:${colours[i]}"></i>${esc(l)}</span>`).join("");
  for(const a of areas){
    const [v]=lookup(a,k);
    const bin=isQuality(k)?v:v==null?5:breaks.filter(t=>v>=t).length;
    shapes.get(a.code).setAttribute("fill",colours[bin]);
  }
  mapCaption=k==="distress"?"ABS National Health Survey 2022, Table 36.8. Modelled adults in private dwellings. Inspect intervals. Exclusions apply.":isQuality(k)?"ABS model 2020–22 · Caution at 25–50% relative error. Withheld for high error or bases under 100.":
    serviceNames[k]?serviceNote:k==="phn"?"AIHW Medicare mental health patients per 1,000 in the whole PHN. Approximate network boundaries from primary SA2 links. Split areas may be misrepresented.":
    k==="growth"?lookup(areas[0],k)[1]:sources[definitions[k][1]][0]+" · "+definitions[k][5];
  $("layerNote").textContent=layerTitle(k)+" · "+mapCaption;
}
// Position labels inside visible polygons. Keep text legible at each zoom.
const labels=document.createElementNS(map.namespaceURI,"g");
labels.setAttribute("pointer-events","none");
map.append(labels);
function placeLabels(){
  labels.replaceChildren();
  if(!$("showLabels").checked || !frame) return;
  map.append(labels);
  const [x,y,w,h]=frame, scale=w/Math.max(300,map.clientWidth);
  const size=scale*12, occupied=[], usedNames=new Set();
  const candidates=areas.map(a=>{
    const [l,t,r,b]=data.paths[a.code];
    const left=Math.max(l,x), top=Math.max(t,y), right=Math.min(r,x+w), bottom=Math.min(b,y+h);
    return {a,left,top,width:right-left,height:bottom-top};
  }).filter(c=>c.width>size*3 && c.height>size*1.8)
    .sort((a,b)=>Number(selected.includes(b.a))-Number(selected.includes(a.a)) || b.width*b.height-a.width*a.height);
  for(const {a,left,top,width,height} of candidates){
    if(occupied.length>=24) break;
    const short=a.name.split(" - ")[0];
    const name=usedNames.has(short)?a.name:short, pad=size*(name.length*.32+1);
    if(usedNames.has(name)) continue;
    const path=shapes.get(a.code);
    for(const [px,py] of [[.5,.5],[.35,.35],[.65,.65],[.35,.65],[.65,.35]]){
      const cx=left+width*px,cy=top+height*py;
      if(cx-pad<x || cx+pad>x+w || cy-size<y || cy+size>y+h ||
          occupied.some(o=>Math.abs(cx-o.cx)<pad+o.pad && Math.abs(cy-o.cy)<size*2) ||
          !path.isPointInFill(new DOMPoint(cx,cy))) continue;
      occupied.push({cx,cy,pad});
      usedNames.add(name);
      const text=document.createElementNS(map.namespaceURI,"text");
      for(const [k,v] of Object.entries({x:cx,y:cy+size*.33,"text-anchor":"middle","font-family":"Arial",
          "font-size":size,"font-weight":600,"paint-order":"stroke",stroke:"white","stroke-width":size*.26,fill:"#102b3b"}))
        text.setAttribute(k,v);
      text.textContent=name;
      labels.append(text);
      break;
    }
  }
}
$("showLabels").onchange=placeLabels;
new ResizeObserver(()=>{if(map.clientWidth) placeLabels()}).observe(map);
function showFrame(){
  map.setAttribute("viewBox",frame.join(" "));
  if(!drag) placeLabels();
}
function fitMap(rows){
  const boxes=rows.map(a=>data.paths[a.code]);
  const x=Math.min(...boxes.map(b=>b[0])), y=Math.min(...boxes.map(b=>b[1]));
  const w=Math.max(...boxes.map(b=>b[2]))-x, h=Math.max(...boxes.map(b=>b[3]))-y;
  const width=Math.max(w,h*1.85,15)*(rows===areas?1.04:1.42);
  frame=[x+(w-width)/2,y+(h-width/1.85)/2,width,width/1.85];
  showFrame();
}
function inspect(a){
  inspected=a;
  $("inspect").value=a.code;
  const k=$("layer").value,[v,note]=lookup(a,k);
  const value=isQuality(k)?qualityLabels[v]:v==null?"Unavailable":mapUnit(k)==="%"?pct(v):fmt(v)+" "+mapUnit(k);
  $("mapValue").textContent=value+" · "+note;
  $("mapPin").disabled=pins.length>=4 || pins.some(p=>signature(p.rows)===a.code);
  $("mapPin").textContent=pins.some(p=>signature(p.rows)===a.code)?"Pinned":"Pin this SA2";
  $("mapAdd").disabled=selected.includes(a)&&!example;
}
function drawMap(){
  if(paintedLayer!==$("layer").value) paint();
  if(mapSelection!==signature(selected)){
    mapSelection=signature(selected);
    for(const [code,p] of shapes){
      const picked=selected.includes(byCode.get(code));
      p.setAttribute("stroke",picked?"#ffb217":"#fff");
      p.setAttribute("stroke-width",picked?"2.2":"0.45");
      if(picked) map.append(p);
    }
    inspected=selected[0];
    fitMap(selected);
  }
  inspect(inspected);
}
$("layer").onchange=drawMap;
$("fit").onclick=()=>fitMap(selected);
$("nation").onclick=()=>fitMap(areas);
$("inspect").onchange=()=>{inspect(byCode.get($("inspect").value));fitMap([inspected])};
$("mapUse").onclick=()=>change([inspected]);
$("mapAdd").onclick=()=>change([...(example?[]:selected),inspected]);
$("mapPin").onclick=()=>pinArea([inspected],label(inspected));
function zoom(scale){
  const [x,y,w,h]=frame;
  if(w*scale<4||w*scale>1000000) return;
  frame=[x+w*(1-scale)/2,y+h*(1-scale)/2,w*scale,h*scale];
  showFrame();
}
$("zoomIn").onclick=()=>zoom(.55);
$("zoomOut").onclick=()=>zoom(1.82);
let drag;
map.onpointerdown=e=>{
  drag={x:e.clientX,y:e.clientY,frame,scale:map.getScreenCTM().a,code:e.target.dataset.code,id:e.pointerId};
  map.setPointerCapture(e.pointerId);
};
map.onpointermove=e=>{
  if(!drag || drag.id!==e.pointerId) return;
  const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
  if(Math.hypot(dx,dy)<4) return;
  drag.moved=true;
  labels.replaceChildren();
  const [x,y,w,h]=drag.frame;
  frame=[x-dx/drag.scale,y-dy/drag.scale,w,h];
  showFrame();
};
map.onpointerup=e=>{
  if(drag && !drag.moved && drag.code) inspect(byCode.get(drag.code));
  drag=null;
  placeLabels();
};
map.onpointercancel=()=>{drag=null;placeLabels()};
$("mapSave").onclick=async()=>{
  const canvas=document.createElement("canvas");
  canvas.width=1850;canvas.height=1430;
  const c=canvas.getContext("2d"), image=new Image(), clone=map.cloneNode(true);
  clone.setAttribute("width",1850);clone.setAttribute("height",1000);
  const url=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)],{type:"image/svg+xml"}));
  const k=paintedLayer, heading=layerTitle(k)+"  "+mapUnit(k), caption=mapCaption;
  const place=(example?"Example · ":"")+title+" · amber outlines show the selection where visible";
  try{
    image.src=url;
    await image.decode();
    c.fillStyle="#fcfaf4";c.fillRect(0,0,1850,1430);
    c.fillStyle="#edf4f6";c.fillRect(0,160,1850,1000);
    c.drawImage(image,0,160);
    c.fillStyle="#102b3b";c.font="bold 30px Arial";c.fillText("Good Measure    /    Mental Wellbeing by Geography",42,44);
    c.font="48px Georgia";c.fillText(heading,42,100,1750);
    c.font="26px Arial";c.fillText(place,42,142,1750);
    keyLabels.forEach((s,i)=>{
      c.fillStyle=colours[i];c.fillRect(42+298*i,1184,32,32);
      c.fillStyle="#102b3b";c.fillText(s,84+298*i,1210,250);
    });
    let y=1260,line="";
    for(const word of caption.split(" ")){
      if(c.measureText(line+word).width>1750){c.fillText(line,42,y);y+=32;line=""}
      line+=word+" ";
    }
    c.fillText(line,42,y);
    c.fillText("Simplified ABS ASGS 2021 SA2 boundaries · Tiny islands omitted · Good Measure, December 2026",42,1400);
    const blob=await new Promise(resolve=>canvas.toBlob(resolve));
    save(new Uint8Array(await blob.arrayBuffer()),"GoodMeasure-"+k+".png","image/png");
  }catch{$("mapStatus").textContent="Map export unavailable in this browser. Try Chrome or Edge."}
  finally{URL.revokeObjectURL(url)}
};
