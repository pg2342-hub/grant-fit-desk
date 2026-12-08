// Thin client for the public Grants.gov REST API (no key needed).
// Docs: https://grants.gov/api/api-guide

const BASE = process.env.GRANTSGOV_BASE ?? "https://api.grants.gov/v1/api";

export type OppHit = {
  id: string;
  number: string;
  title: string;
  agencyCode?: string;
  agency?: string;
  openDate?: string;
  closeDate?: string;
  oppStatus?: string;
  docType?: string;
  alnist?: string[];
};

export type Opportunity = {
  id: string;
  number: string;
  title: string;
  agency: string;
  status: string;
  postedDate: string | null;
  closeDate: string | null; // ISO yyyy-mm-dd or null when not stated
  awardCeiling: number | null;
  awardFloor: number | null;
  estimatedFunding: number | null;
  expectedAwards: number | null;
  applicantTypes: { id: string; description: string }[];
  categories: string[];
  costSharing: boolean | null;
  description: string;
  url: string;
};

async function post(path: string, body: unknown, attempt = 1): Promise<any> {
  const res = await fetch(`${BASE}/${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if ((res.status === 429 || res.status >= 500) && attempt < 4) {
    await new Promise((r) => setTimeout(r, 1500 * attempt));
    return post(path, body, attempt + 1);
  }
  if (!res.ok) throw new Error(`Grants.gov ${path} ${res.status}: ${await res.text()}`);
  const json = await res.json();
  if (json.errorcode && json.errorcode !== 0) throw new Error(`Grants.gov ${path} error ${json.errorcode}: ${json.msg}`);
  return json.data ?? json;
}

export async function search(params: {
  keyword?: string;
  fundingCategories?: string;
  eligibilities?: string;
  oppStatuses?: string;
  rows?: number;
  startRecordNum?: number;
}): Promise<{ hitCount: number; hits: OppHit[] }> {
  const data = await post("search2", { oppStatuses: "posted", rows: 100, ...params });
  return { hitCount: Number(data.hitCount ?? 0), hits: (data.oppHits ?? []) as OppHit[] };
}

export async function searchAll(params: Parameters<typeof search>[0], cap = 2000): Promise<OppHit[]> {
  const out: OppHit[] = [];
  let start = 0;
  for (;;) {
    const { hitCount, hits } = await search({ ...params, rows: 100, startRecordNum: start });
    out.push(...hits);
    start += hits.length;
    if (hits.length === 0 || start >= hitCount || start >= cap) break;
  }
  return out;
}

export async function fetchRaw(id: string): Promise<any> {
  return post("fetchOpportunity", { opportunityId: Number(id) });
}

// Grants.gov dates arrive as "MMDDYYYY", "MM/DD/YYYY" or "Mon DD, YYYY ..."; normalise to ISO.
export function isoDate(v: unknown): string | null {
  if (v == null || v === "") return null;
  const s = String(v).trim();
  let m = s.match(/^(\d{2})(\d{2})(\d{4})$/);
  if (m) return `${m[3]}-${m[1]}-${m[2]}`;
  m = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})/);
  if (m) return `${m[3]}-${m[1].padStart(2, "0")}-${m[2].padStart(2, "0")}`;
  m = s.match(/^\d{4}-\d{2}-\d{2}/);
  if (m) return m[0];
  const d = new Date(s.replace(/ (EST|EDT|ET)$/, ""));
  return isNaN(d.getTime()) ? null : d.toISOString().slice(0, 10);
}

function num(v: unknown): number | null {
  if (v == null || v === "" || v === "none" || v === "N/A") return null;
  const n = Number(String(v).replace(/[$,]/g, ""));
  return Number.isFinite(n) && n > 0 ? n : null;
}

export function decode(s: string): string {
  return s
    .replace(/&#(\d+);/g, (_, n) => (Number(n) === 8203 ? "" : String.fromCharCode(Number(n))))
    .replace(/&ndash;|&mdash;/g, "-")
    .replace(/&nbsp;/g, " ")
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&rsquo;|&lsquo;/g, "'")
    .replace(/&amp;/g, "&");
}

function strip(html: unknown): string {
  return decode(String(html ?? "").replace(/<[^>]+>/g, " "))
    .replace(/\s+/g, " ")
    .trim();
}

export function normalise(hit: OppHit, raw: any): Opportunity {
  const syn = raw?.synopsis ?? raw?.forecast ?? {};
  const types = (syn.applicantTypes ?? []).map((t: any) => ({ id: String(t.id ?? t.code ?? ""), description: String(t.description ?? "") }));
  const cats = (syn.fundingActivityCategories ?? []).map((c: any) => String(c.id ?? c.description ?? c));
  const cs = syn.costSharing;
  return {
    id: String(hit.id),
    number: hit.number,
    title: strip(hit.title),
    agency: hit.agency ?? syn.agencyName ?? hit.agencyCode ?? "",
    status: hit.oppStatus ?? "",
    postedDate: isoDate(syn.postingDate ?? hit.openDate),
    closeDate: isoDate(syn.responseDate ?? syn.responseDateStr ?? hit.closeDate),
    awardCeiling: num(syn.awardCeiling),
    awardFloor: num(syn.awardFloor),
    estimatedFunding: num(syn.estimatedFunding),
    expectedAwards: num(syn.numberOfAwards),
    applicantTypes: types,
    categories: cats,
    costSharing: cs === true || cs === "Yes" || cs === "Y" ? true : cs === false || cs === "No" || cs === "N" ? false : null,
    description: strip(syn.synopsisDesc ?? syn.forecastDesc).slice(0, 4000),
    url: `https://www.grants.gov/search-results-detail/${hit.id}`,
  };
}
