// Every audience uses the same reviewed indicators, dates and disclosure rules.
const formats={
  board:["Board decision paper","Resolution sought","Options and organisational risk","What can the board approve now? Compare the proposed change with continuing current delivery, including financial and safeguarding risks.","Accountable executive and next board review"],
  grant:["Funding application","Funding request and term","Delivery model and additional capacity","Specify funded places, staffing, delivery partners and the referral pathway. Explain what the grant adds to existing delivery.","Milestones, reporting and sustainability"],
  mp:["Letter to a local MP","Action requested from the member","Local implications","Identify the portfolio responsible and request a meeting with community representatives. Check which parts of the electorate are covered.","Requested response date and community feedback"],
  department:["Departmental policy brief","Recommended policy or commissioning change","Implementation and trade-offs","Identify the program rule, affected pathway and feasible alternative. Describe who can authorise the change and how it will be tested.","Responsible branch and review timetable"],
  inquiry:["Parliamentary inquiry submission","Recommendations to the committee","Evidence against the terms of reference","Quote the relevant term of reference and link each recommendation to evidence. Confirm publication and confidentiality arrangements.","Implementation, oversight and public reporting"],
  phn:["Primary Health Network proposal","Commissioning decision requested","Pathway and service coordination","Set out referral criteria, warm handovers and access for people outside Medicare pathways. Verify the actual PHN boundary.","Commissioning milestones and access measures"],
  council:["Council briefing","Motion or local action requested","Local delivery and partnerships","Specify council levers such as accessible venues, transport and outreach. Confirm the LGA boundary before using local figures.","Responsible officer and public progress report"],
  media:["Media briefing","Key message and requested action","Why this matters locally","Use a dated finding, its limits and a specific action. Confirm spokesperson authority and avoid identifying individuals.","Approved contact and next public update"]
};
const fields={
  author:"Organisation and preparation date", recipient:"Recipient or committee",
  ask:"Decision requested, amount if relevant and deadline",
  local:"Local evidence, period and source",
  proposal:"Proposed response, partners and alternative considered",
  costs:"Resources, assumptions and financial risks",
  impact:"Expected outcome, baseline, target and measurement method",
  follow:"Owner, next review and public feedback",
  voice:"Agreed lived-experience wording, without names or identifying details"
};
$("audience").innerHTML=options(Object.entries(formats).map(([k,[title]])=>[k,title]));
$("paperFields").innerHTML=Object.entries(fields).map(([key,name],i)=>`<label>${name}${i<2?`<input id="doc_${key}" maxlength="160">`:`<textarea id="doc_${key}" rows="2" maxlength="1800"></textarea>`}</label>`).join("");
const field=k=>$("doc_"+k).value.trim();
const hasPaperData=()=>Object.keys(fields).some(k=>field(k))||$("attachRegion").checked||$("voiceConsent").checked;
function clearPaper(){
  Object.keys(fields).forEach(k=>$("doc_"+k).value="");
  $("voiceConsent").checked=$("attachRegion").checked=false;
}
$("erasePaper").onclick=()=>{clearPaper();draft()};
$("paperFields").oninput=e=>{
  if(["doc_voice","doc_recipient"].includes(e.target.id)) $("voiceConsent").checked=false;
  draft();
};
$("voiceConsent").onchange=$("attachRegion").onchange=draft;
$("audience").onchange=()=>{$("voiceConsent").checked=false;draft()};
$("toBoard").onclick=()=>{
  if($("audience").value!=="board") $("voiceConsent").checked=false;
  $("audience").value="board";draft();$("papers").scrollIntoView();$("doc_author").focus({preventScroll:true});
};
function dashboard(){
  const before=measure(selected,"erp2021").count,now=measure(selected,"erp2025").count,delta=growth(selected);
  const population=delta==null?"Population change unavailable. Check the area coverage and size of the 2021 base.":
    `Estimated residents changed from ${fmt(before)} in 2021 to ${fmt(now)} in 2025 (${now>before?"+":""}${fmt(now-before)}, ${pct(delta)}).`;
  const signals=[...new Set([...focus[topic],"rent_cost","vehicle","help_child","english"])]
    .filter(k=>definitions[k][3]).map(k=>{
      const m=localMeasure(k), b=measure(peerRows,k);
      return {k,m,b,gap:diff(m,b)};
    });
  const gaps=signals.filter(r=>r.gap && !r.k.endsWith("_unknown")).sort((a,b)=>(b.m.rate-b.b.rate)-(a.m.rate-a.b.rate));
  const chosen=gaps.filter(r=>r.m.rate>r.b.rate && r.gap!== "0.0 pp").slice(0,3);
  const peerSummary=chosen.length?chosen.map(({k,m,b,gap})=>
    `${definitions[k][0]} · ${pct(m.rate)} here and ${pct(b.rate)} across peers (${gap}). Local base ${fmt(m.den)} ${scope(k)}.`).join("\n"):
    peerRows.length?"No positive difference at displayed precision among comparable indicators. Check missing data and absolute volumes.":"Insufficient matches for a benchmark. Review the comparison settings.";
  const missed=signals.filter(r=>r.m.rate==null).map(r=>definitions[r.k][0]);
  const model=localMeasure("any");
  const limits=[model.count==null?"Mental health model · "+model.status:"", missed.length?"Local shares unavailable or withheld for "+missed.join(", ")+".":""].filter(Boolean).join(" ");
  const access=serviceEvidence() || "No approved service evidence entered. Check recent referrals, waiting time and unsuccessful requests before estimating a gap.";
  const capacity=[calculate("Planning"),calculate("Funding"),calculate("Reporting")].filter(Boolean).join("\n");
  const next=topic==="Homelessness"?"Check housing exits and unsuccessful accommodation requests with housing partners.":
    topic==="Disability"?"Compare accessible referral completion and waiting times by access requirements.":
    topic==="Mental health"?"Review follow-up after discharge and costs of ongoing care.":"Check whether the referral pathway works across mental health, housing and disability services.";
  const cards=[
    ["Population and capacity",population+" "+(delta>0?"Has service capacity kept pace with population growth?":"Check changes in the mix of referrals and staffing.")],
    ["Where to investigate",peerSummary+"\nLargest positive differences among reviewed 2021 shares, in percentage points. These are descriptive. Check age mix and changes since the Census."],
    ["Who may be missed?",angles[topic]+" Compare referral, intake and completion counts for the same eligible group and period. Area profiles alone cannot identify under-reach."],
    ["Access evidence",access],["Resources and outcomes",capacity||"Cost a proposal or estimate session capacity in the brief below. Confirm delivery hours, accessibility costs and repeat visits."],
    ["Evidence risks",limits||"Figures span different periods and populations. Validate local patterns with people affected before scaling a response."],
    ["Decision for review",field("ask")||next]
  ];
  $("dashboard").innerHTML=cards.map(([head,body])=>`<div><h4>${head}</h4><p>${esc(body)}</p></div>`).join("")+'<button id="seePeers" class="link">Check peer selection</button>';
  $("seePeers").onclick=()=>{view="Compare areas";updateTools();$("comparePanel").scrollIntoView()};
  return {population,peerSummary,limits,capacity,next};
}
let paper=[];
function renderPaper(lines,context,refs){
  const {population,peerSummary,limits,capacity,next}=dashboard();
  const kind=$("audience").value,[name,ask,plan,prompt,follow]=formats[kind];
  const missing=[];
  paper=[];
  function para(value,style="body"){if(value) paper.push([style,value])}
  const heading=value=>para(value,"heading");
  function entry(k,hint=fields[k]){
    if(!field(k)) missing.push(fields[k]);
    para(field(k)||"["+hint+"]");
  }
  para(name+(example?" · EXAMPLE":""),"title");
  para(title+" · "+topic,"subtitle");
  entry("author");entry("recipient");
  heading(ask);entry("ask");
  heading("Community context");
  para(population);
  lines.forEach(l=>para(l));
  if(kind==="board"||kind==="grant"){
    heading("Questions for the decision-maker");
    para(next);para(peerSummary);para(limits);
  }
  heading("Local evidence and community perspective");
  entry("local");para(serviceEvidence());
  if(field("voice") && $("voiceConsent").checked) para(field("voice"));
  heading(plan);entry("proposal",prompt);
  if(kind!=="media"||field("costs")){
    heading("Cost and delivery risks");entry("costs");para(capacity);
  }
  heading("How progress will be measured");entry("impact");heading(follow);entry("follow");
  const sourcesUsed=new Set([...refs,sources.erp.join(" · ")]);
  if($("attachRegion").checked){
    heading("Separate regional context");
    para("Each figure covers its named geography. These boundaries can differ from the selected catchment.");
    regionalText.forEach(l=>para(l));
    sourcesUsed.add(sources.services.join(" · "));
    if($("district").value) for(const key of ["providers","participants"]) sourcesUsed.add(sources[key].join(" · "));
  }
  heading("Scope and limitations");
  para("2021 SA2s · "+selected.map(label).join(", "),"note");
  if(territoryName) para("Indicative grouping using largest land overlap for councils or primary correspondence for PHNs. Check split areas.","note");
  context.forEach(l=>para(l,"note"));
  if(kind==="board"||kind==="grant"){
    para("2021 Census and housing shares · pp means percentage points. "+peerDescription,"note");
    for(const key of ["census","housing"]) sourcesUsed.add(sources[key].join(" · "));
  }
  heading("Sources");
  para("Good Measure · Mental Wellbeing by Geography · December 2026","note");
  for(const s of sourcesUsed) para(s,"note");
  if(missing.length) paper.unshift(["note","DRAFT · Complete the bracketed fields before circulation."]);
  $("paperStatus").textContent=[missing.length?missing.length+" fields left as prompts.":"Review figures and permissions before circulation.",
    field("voice")&&!$("voiceConsent").checked?"Unapproved community wording excluded.":"",
    serviceEvidence()===null?"Unapproved or incomplete service evidence excluded.":"",
    "Only the document fields, approved evidence and relevant calculator results are included. Short brief notes stay separate."].filter(Boolean).join(" ");
  $("preview").innerHTML=paper.map(([style,value])=>`<p class="${style}">${esc(value)}</p>`).join("");
}
$("printPaper").onclick=()=>{
  const copy=$("preview").cloneNode(true);
  copy.id="printDocument";document.body.append(copy);document.body.classList.add("paperPrint");
  window.print();
  document.body.classList.remove("paperPrint");copy.remove();
};

// Minimal OPC package. Store UTF-8 entries uncompressed so export works offline.
function zipParts(files){
  const encode=s=>new TextEncoder().encode(s);
  const bytes=[];
  const put=(n,size=2)=>{for(let i=0;i<size;i++) bytes.push(n>>>(8*i)&255)};
  const add=buf=>{for(const b of buf) bytes.push(b)};
  const entries=Object.entries(files).map(([name,content])=>{
    const path=encode(name),buf=encode(content),offset=bytes.length;
    let crc=-1;
    for(const b of buf){
      crc^=b;
      for(let j=0;j<8;j++) crc=(crc>>>1)^((crc&1)?0xedb88320:0);
    }
    const common=()=>{
      put(20);put(0x800);put(0);put(0);put(33);
      put(~crc,4);put(buf.length,4);put(buf.length,4);put(path.length);put(0);
    };
    put(0x04034b50,4);common();add(path);add(buf);
    return ()=>{
      put(0x02014b50,4);put(20);common();put(0);put(0);put(0);put(0,4);put(offset,4);add(path);
    };
  });
  const start=bytes.length;
  entries.forEach(fn=>fn());
  const length=bytes.length-start;
  put(0x06054b50,4);put(0);put(0);put(entries.length);put(entries.length);put(length,4);put(start,4);put(0);
  return new Uint8Array(bytes);
}
function wordDocument(paragraphs){
  const body=paragraphs.map(([style,value])=>{
    const size={title:40,heading:27,subtitle:25,body:22,note:19}[style];
    const content=esc(value).replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\uFFFE\uFFFF]/g,"").replaceAll("\n",'</w:t><w:br/><w:t xml:space="preserve">');
    const head=["heading","title","subtitle"].includes(style);
    return `<w:p><w:pPr>${head?"<w:keepNext/>":""}<w:spacing w:before="${head?160:0}" w:after="110"/>${style==="heading"?'<w:outlineLvl w:val="0"/>':""}</w:pPr><w:r><w:rPr><w:rFonts w:ascii="${head?"Georgia":"Arial"}" w:hAnsi="${head?"Georgia":"Arial"}"/>${head?"<w:b/>":""}<w:color w:val="${style==="heading"?"2166AC":"102B3B"}"/><w:sz w:val="${size}"/></w:rPr><w:t xml:space="preserve">${content}</w:t></w:r></w:p>`;
  }).join("");
  return zipParts({
    "[Content_Types].xml":'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
    "_rels/.rels":'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
    "word/document.xml":`<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>${body}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080" w:header="500" w:footer="500" w:gutter="0"/></w:sectPr></w:body></w:document>`
  });
}
$("word").onclick=()=>save(wordDocument(paper),$("audience").value+"-"+selected[0].code+".docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document");
