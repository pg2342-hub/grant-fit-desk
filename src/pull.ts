// Pull every posted Grants.gov opportunity in the org's funding categories, with full detail.
// Writes data/opportunities.json and data/pull_meta.json.

import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { searchAll, fetchRaw, normalise, type OppHit, type Opportunity } from "./grantsgov.ts";

const profile = JSON.parse(readFileSync("org/profile.json", "utf8"));
const cats: string[] = profile.rules.funding_categories;

mkdirSync("data", { recursive: true });

const byId = new Map<string, OppHit>();
const perCategory: Record<string, number> = {};
for (const c of cats) {
  const hits = await searchAll({ fundingCategories: c, oppStatuses: "posted" });
  perCategory[c] = hits.length;
  for (const h of hits) byId.set(String(h.id), h);
}
console.log(`search: ${[...byId.keys()].length} unique posted opportunities across ${cats.join(", ")}`);

const hits = [...byId.values()];
const out: Opportunity[] = [];
const failed: string[] = [];
let sampleSaved = false;
const CONCURRENCY = 4;
for (let i = 0; i < hits.length; i += CONCURRENCY) {
  const batch = hits.slice(i, i + CONCURRENCY);
  const results = await Promise.allSettled(batch.map((h) => fetchRaw(h.id)));
  results.forEach((r, j) => {
    if (r.status === "fulfilled") {
      if (!sampleSaved) {
        writeFileSync("data/raw_sample.json", JSON.stringify(r.value, null, 2));
        sampleSaved = true;
      }
      out.push(normalise(batch[j], r.value));
    } else failed.push(String(batch[j].id));
  });
}

out.sort((a, b) => (a.closeDate ?? "9999").localeCompare(b.closeDate ?? "9999"));
writeFileSync("data/opportunities.json", JSON.stringify(out, null, 1));
const meta = {
  pulledAt: new Date().toISOString(),
  source: "Grants.gov search2 + fetchOpportunity (public API, no key)",
  categories: cats,
  perCategory,
  unique: hits.length,
  detailed: out.length,
  detailFailed: failed,
};
writeFileSync("data/pull_meta.json", JSON.stringify(meta, null, 2));
console.log(JSON.stringify(meta, null, 2));
