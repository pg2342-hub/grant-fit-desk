// Send each opportunity that passed the hard rules, and has not been sent before, to the
// workspace app's "Webhook Received" automation. One POST per opportunity, flat fields so the
// automation can map them straight onto the Opportunities table.

import { existsSync, readFileSync, writeFileSync } from "node:fs";
import type { Opportunity } from "./grantsgov.ts";
import type { Verdict } from "./rules.ts";

const url = process.env.TASKADE_WEBHOOK_URL;
const dryRun = !url || process.argv.includes("--dry-run");
const limit = Number(process.env.PUSH_LIMIT ?? 50);

const opps: Opportunity[] = JSON.parse(readFileSync("data/opportunities.json", "utf8"));
const verdicts: Verdict[] = JSON.parse(readFileSync("data/screened.json", "utf8"));
const sentPath = "data/sent.json";
const sent: Record<string, string> = existsSync(sentPath) ? JSON.parse(readFileSync(sentPath, "utf8")) : {};

const byId = new Map(opps.map((o) => [o.id, o]));
const todo = verdicts.filter((v) => v.outcome === "pass" && !sent[v.id]).slice(0, limit);

export function payload(o: Opportunity, v: Verdict) {
  return {
    opportunity_id: o.id,
    number: o.number,
    title: o.title,
    agency: o.agency,
    close_date: o.closeDate ?? "",
    days_to_close: v.daysToClose ?? "",
    award_ceiling: o.awardCeiling ?? "",
    award_floor: o.awardFloor ?? "",
    expected_awards: o.expectedAwards ?? "",
    eligibility: o.applicantTypes.map((t) => t.description).join("; "),
    cost_sharing: o.costSharing === null ? "not stated" : o.costSharing ? "yes" : "no",
    rule_flags: v.flags.join(" | "),
    summary: o.description.slice(0, 1500),
    grants_gov_url: o.url,
  };
}

let ok = 0;
for (const v of todo) {
  const o = byId.get(v.id)!;
  const body = payload(o, v);
  if (dryRun) {
    if (ok === 0) console.log(JSON.stringify(body, null, 2));
    ok++;
    continue;
  }
  const res = await fetch(url!, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) {
    console.error(`push ${o.id} failed: ${res.status} ${await res.text()}`);
    continue;
  }
  sent[o.id] = new Date().toISOString();
  ok++;
  await new Promise((r) => setTimeout(r, 400));
}
if (!dryRun) writeFileSync(sentPath, JSON.stringify(sent, null, 1));
console.log(`${dryRun ? "dry run" : "pushed"}: ${ok} of ${todo.length} new opportunities`);
