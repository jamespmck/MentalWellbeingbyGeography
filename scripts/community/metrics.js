"use strict";
const sources = {
  housing: ["ABS Data by region 2011–25, Housing, Table 1, 2021 SA2s",
    "https://www.abs.gov.au/methodologies/data-region-methodology/2011-25"],
  services: ["AIHW Regional mental health profiles, 2021–22 SA3 snapshot",
    "https://www.aihw.gov.au/mental-health/monitoring/regional-profiles"],
  participants: ["NDIA Participant numbers and plan budgets, September 2026",
    "https://dataresearch.ndis.gov.au/datasets/participant-datasets"],
  providers: ["NDIA Active providers, September 2026",
    "https://dataresearch.ndis.gov.au/datasets/provider-datasets"],
  ndis: ["NDIA Participants by SA2 and SA3, September 2026 release",
    "https://dataresearch.ndis.gov.au/datasets/participant-datasets"],
  model: ["ABS National Study of Mental Health and Wellbeing 2020–22, SA2 modelled estimates (May 2026)",
    "https://www.abs.gov.au/statistics/health/mental-health/national-study-mental-health-and-wellbeing/2020-2022"],
  census: ["ABS 2021 Census, General Community Profile, SA2",
    "https://www.abs.gov.au/census/find-census-data/datapacks"],
  home: ["ABS Estimating Homelessness, Census 2021",
    "https://www.abs.gov.au/statistics/people/housing/estimating-homelessness-census/2021"],
  erp: ["ABS Data by region 2011–25, Population and people, SA2",
    "https://www.abs.gov.au/methodologies/data-region-methodology/2011-25"],
  medicare: ["AIHW Medicare mental health services, PHN and SA4, 2024–25 release",
    "https://www.aihw.gov.au/mental-health/topic-areas/community-based-services/medicare-mental-health"]
};
const modelNote = "Modelled for usual residents aged 16–85 in private dwellings. Excludes Very Remote areas and discrete Aboriginal and Torres Strait Islander communities. The model population is specific to this study. Estimates cannot establish demand, severity of local service gaps or individual risk.";
const homeNote = "Where people were counted on Census night, including people in severely crowded dwellings. COVID-19 accommodation measures affected this snapshot. Some people may have been missed. A zero cannot rule out homelessness.";
const censusNote = "Census counts are randomly adjusted for privacy. Totals can differ. Shares include unstated responses in the table base. Use caution with small counts. Groups overlap and must not be added.";
const modelStatus = {
  excluded: "Outside ABS model coverage",
  unreliable: "Withheld • ABS error over 50% or ** flag",
  small: "Withheld • model base under 100",
  missing: "No published model estimate",
  caution: "Use with caution • ABS * or error at least 25%",
  available: "Modelled estimate"
};
const definitions = {
  rent_cost: ["Rent above 30% of imputed income","housing","Table 1","renting_base","renting households","Rent above 30% of imputed household income. Includes all income levels. This threshold alone cannot establish hardship."],
  mortgage_cost: ["Mortgage above 30% of imputed income","housing","Table 1","mortgage_base","households with mortgages","Repayments above 30% of imputed household income. Check current repayments and disposable income locally."],
  bedrooms: ["Extra bedrooms needed","housing","Table 1","dwelling_base","occupied private dwellings","Housing suitability measure. Excludes visitor-only and other non-classifiable households. Overlaps with severe crowding and cannot be added to homelessness."],
  ...Object.fromEntries([["child","0–14"],["adult","15–64"],["older","65+"]].map(([key,age])=>["help_"+key,
    ["Core activity assistance at ages "+age,"census","G18","help_"+key+"_base","people aged "+age,
    "Age-specific need for assistance with mobility, communication or self-care. Sums of adjusted Census bands can differ from published totals."]])),
  young_carer:["Unpaid assistance at ages 15–24","census","G25","young_carer_base","people aged 15–24","Young people providing unpaid help for disability, illness or ageing in the preceding fortnight. No information on hours or intensity."],
  any: ["Any 12-month mental disorder", "model", "Persons", "", "people", modelNote],
  severe: ["12-month mental disorder classified as severe", "model", "Severe severity – Persons", "", "people", modelNote + " A subset of the any-disorder measure."],
  homeless: ["People experiencing homelessness", "home", "5.3", "", "people", homeNote],
  assistance: ["Need for help with core activities", "census", "G18", "assistance_base", "people", "Help or supervision with self-care, mobility or communication due to disability, long-term conditions or age. This captures only one aspect of disability."],
  condition: ["Reported long-term mental health condition", "census", "G19", "condition_base", "people", "Reported as diagnosed by a doctor or nurse, including depression or anxiety. All ages. Different scope from the 12-month model."],
  both: ["Mental health condition among people needing help", "census", "G21", "both_base", "people needing help with core activities", "Direct Census cross-tabulation of reported long-term mental health conditions and core activity assistance. It cannot identify the reason for assistance, psychosocial disability or NDIS eligibility."],
  carer: ["Provided unpaid assistance", "census", "G25", "carer_base", "people aged 15+", "Help in the preceding two weeks to someone with disability, a long-term illness or needs related to age."],
  youth: ["Long-term mental health condition at ages 15–24", "census", "G19", "youth_base", "people aged 15–24", "Reported diagnosed condition among young people. Cannot measure all distress or service need."],
  rent: ["Renting", "census", "G37", "rent_base", "occupied private dwellings", "Tenure alone does not establish financial stress or housing insecurity."],
  public: ["Rented from a state or territory housing authority", "census", "G37", "rent_base", "occupied private dwellings", "Part of the renting total. This does not measure vacancies or waiting lists."],
  community: ["Rented from a community housing provider", "census", "G37", "rent_base", "occupied private dwellings", "Part of the renting total. Check current supply and eligibility with local providers."],
  vehicle: ["No motor vehicle", "census", "G34", "vehicle_base", "occupied private dwellings", "Check public transport, travel costs and outreach options with residents."],
  alone: ["One-person household", "census", "G42", "alone_base", "occupied private dwellings", "Living alone is distinct from feeling isolated."],
  english: ["Uses another language and speaks English poorly or not at all", "census", "G13", "language_base", "people", "Self-reported English proficiency. Ask about preferred languages and communication support."],
  volunteer: ["Volunteered through a group or organisation", "census", "G23", "volunteer_base", "people aged 15+", "Voluntary work in the preceding 12 months. Explore local partnerships without assuming spare capacity."],
  condition_unknown: ["Long-term condition question unanswered", "census", "G19", "condition_base", "people", "Missing information cannot establish absence of a condition."],
  assistance_unknown: ["Assistance question unanswered", "census", "G18", "assistance_base", "people", "Missing information cannot establish absence of need."],
  population: ["Census usual residents", "census", "G01", "", "people", "All ages. A different population base from the ABS model and estimated resident population."],
  erp2021: ["Estimated resident population in 2021", "erp", "2021", "", "people", "All ages. Compare only with the 2025 estimate."],
  erp2025: ["Estimated resident population in 2025", "erp", "2025", "", "people", "All ages. Do not apply historical prevalence to this population."]
};
const fmt = n => n == null ? "—" : n.toLocaleString("en-AU");
const pct = n => n == null ? "—" : n.toFixed(1) + "%";
const period = key => ({model:"2020–22", census:"2021", housing:"2021", home:"2021", erp:key.slice(-4)})[definitions[key][1]];
const sum = nums => nums.reduce((a,b) => a+b, 0);
function measure(rows, key) {
  const [,type,,base] = definitions[key];
  const n = rows.length;
  if (!n) return {status:"No areas selected"};
  if (type === "model") {
    const values = rows.map(row => row[key]);
    const present = values.filter(v => v[1] != null);
    if (present.length !== n) {
      const reasons = [...new Set(values.filter(v => v[1] == null).map(v => modelStatus[v[0]]))];
      return {status:(n > 1 ? "No total • " + present.length + "/" + n + " usable. " : "") + reasons.join(". ")};
    }
    if (n === 1) {
      const [flag,count,den,error,rate,low,high] = values[0];
      return {count,den,error,rate,low,high,status:modelStatus[flag]};
    }
    // ABS workbook, Calculating RRMSEs and Calculating CIs, independent SA2 errors.
    const count = sum(values.map(v => v[1])), den = sum(values.map(v => v[2]));
    if (!count || !den) return {status:"No calculable aggregate uncertainty"};
    const error = Math.sqrt(sum(values.map(v => (v[1]*v[3])**2))) / count;
    const rate = 100*count/den, width = 1.96*rate*error/100;
    const caution = values.filter(v=>v[0]==="caution").length;
    return {count,den,error,rate,low:Math.max(0,rate-width),high:Math.min(100,rate+width),
      status:"Combined estimate" + (caution ? " • use caution with " + caution + " component area(s)" : "")};
  }
  const present = rows.filter(r => r[key] != null && (!base || r[base] != null));
  if (present.length !== n) return {status:"Incomplete • " + present.length + "/" + n + " available"};
  const count = sum(rows.map(r => r[key]));
  if (!base) return {count,status: key === "homeless" && n>1 ? "Sum of adjusted SA2 counts" : "Published count" };
  const den = sum(rows.map(r => r[base]));
  if (den < 100 || count > den) return {count,den,status:den<100 ? "Share withheld • base under 100" : "Share withheld • adjusted count exceeds base"};
  return {count,den,rate:100*count/den,status:"Census share"};
}
function csvString(records) {
  const escape = cell => {
    const s = String(cell ?? "");
    const safe = typeof cell === "string" && /^\s*[=+@-]/.test(s) ? "'" + s : s;
    return '"' + safe.replaceAll('"','""') + '"';
  };
  return "\uFEFF" + records.map(r=>r.map(escape).join(",")).join("\r\n");
}
if (typeof module !== "undefined") module.exports = {measure, csvString, definitions};

function growth(rows) {
  const before=measure(rows,"erp2021").count, now=measure(rows,"erp2025").count;
  return before>=100 && now!=null ? 100*(now/before-1) : null;
}
// Use a single demographic frame for all matching fields, including the weights.
function peerProfile(rows) {
  const population=sum(rows.map(r=>r.population));
  const sizes=new Map();
  for(const a of rows) sizes.set(a.remote,(sizes.get(a.remote)||0)+a.population);
  const remote=[...sizes].find(([,n])=>n>=.7*population)?.[0];
  const deciles=rows.filter(a=>a.irsd!=null).sort((a,b)=>a.irsd-b.irsd);
  const covered=sum(deciles.map(a=>a.population));
  let cumulative=0;
  const median=covered>=.9*population ? deciles.find(a=>(cumulative+=a.population)>=covered/2)?.irsd : null;
  return {rows,population,remote,median};
}
function findPeers(rows,pool,strict){
  const p=peerProfile(rows), used=new Set(rows.map(a=>a.code));
  if(!p.remote || p.population<100 || (strict && !p.median)) return [];
  return pool.filter(q=>q.remote===p.remote && q.population>=100 &&
    q.population>=p.population/2 && q.population<=p.population*2 &&
    (!strict || (q.median && Math.abs(q.median-p.median)<=1)) &&
    !q.rows.some(a=>used.has(a.code)))
    .sort((a,b)=>Math.abs(Math.log(a.population/p.population))-Math.abs(Math.log(b.population/p.population))
      || a.rows[0].code.localeCompare(b.rows[0].code)).slice(0,8);
}
function referenceMeasure(rows,k,wide){
  if(!wide || definitions[k][1]!=="housing") return measure(rows,k);
  const valid=rows.filter(a=>a[k]!=null && a[definitions[k][3]]!=null);
  const m=measure(valid,k);
  m.coverage=fmt(valid.length)+" of "+fmt(rows.length)+" SA2s with data";
  m.status+=" · "+m.coverage;
  return m;
}
if(typeof module!=="undefined") Object.assign(module.exports,{peerProfile,findPeers,growth,referenceMeasure});
