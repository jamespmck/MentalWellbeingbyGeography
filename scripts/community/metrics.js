"use strict";
const sources = {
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
const period = key => ({model:"2020–22", census:"2021", home:"2021", erp:key.slice(-4)})[definitions[key][1]];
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
