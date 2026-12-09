// Hard eligibility rules, applied in code before any model sees an opportunity.
// Each rule returns pass, drop (with the reason), or flag (passes, but a person should look).

import type { Opportunity } from "./grantsgov.ts";

export type Rules = {
  eligible_applicant_codes: string[];
  min_days_to_prepare: number;
  max_award_usd: number;
  min_award_usd: number;
  funding_categories: string[];
  cost_share_ok: boolean;
};

export type Verdict = {
  id: string;
  outcome: "pass" | "drop";
  droppedBy: string | null; // first rule that dropped it
  reasons: string[];
  flags: string[];
  daysToClose: number | null;
};

export const RULE_ORDER = ["scope", "eligibility", "deadline", "award_size", "cost_share"] as const;

// NIH-style activity codes in titles, e.g. "(R01 Clinical Trial Optional)", "(K99/R00)", "(UG3/UH3)".
const ACTIVITY_CODE = /\((?:R|U|K|F|T|P|S|X|D|G|M|UG|UH|UM|DP|OT)\d{2}\b/;

// Programs the org does not run: research and research training, work abroad, invitation-only rounds.
export function scopeMiss(o: Opportunity): string | null {
  const code = o.title.match(ACTIVITY_CODE);
  if (/National Institutes of Health/i.test(o.agency) || code)
    return `Research or research-training grant${code ? ` (${code[0].slice(1)})` : ""}; the org does not run research`;
  if (o.title.trim() === o.number.trim())
    return "Placeholder notice: the title is only its number and no program is described";
  if (/^NOT-/.test(o.number)) return "Notice about another announcement, not a funding opportunity";
  if (/^(U\.S\. Mission|U\.S\. Embassy|Embassy)|Global Health Security/i.test(o.agency))
    return "International program; the org works only in Maricopa County";
  if (/invited/i.test(o.title)) return "Invitation-only round";
  return null;
}

export function daysBetween(fromIso: string, toIso: string): number {
  return Math.round((Date.parse(toIso + "T00:00:00Z") - Date.parse(fromIso + "T00:00:00Z")) / 86400000);
}

export function screen(o: Opportunity, rules: Rules, todayIso: string): Verdict {
  const reasons: string[] = [];
  const flags: string[] = [];
  let droppedBy: string | null = null;
  const drop = (rule: string, why: string) => {
    if (!droppedBy) droppedBy = rule;
    reasons.push(why);
  };

  // 0. Programs the org does not run
  const miss = scopeMiss(o);
  if (miss) drop("scope", miss);

  // 1. Who may apply
  const codes = o.applicantTypes.map((t) => t.id);
  if (codes.length === 0) flags.push("Grants.gov lists no applicant types; read the notice");
  else if (!codes.some((c) => rules.eligible_applicant_codes.includes(c)))
    drop("eligibility", `Open only to: ${o.applicantTypes.map((t) => t.description).join("; ")}`);
  else if (!codes.includes("12") && !codes.includes("99"))
    flags.push("Eligibility is 'Others (see text)'; confirm nonprofits qualify");

  // 2. Enough time to write it
  const days = o.closeDate ? daysBetween(todayIso, o.closeDate) : null;
  if (days === null) flags.push("No close date listed (rolling or forecast)");
  else if (days < 0) drop("deadline", `Closed ${-days} days ago`);
  else if (days < rules.min_days_to_prepare) drop("deadline", `Closes in ${days} days; needs ${rules.min_days_to_prepare}`);

  // 3. Award size the org can win and manage
  if (o.awardFloor !== null && o.awardFloor > rules.max_award_usd)
    drop("award_size", `Smallest award $${o.awardFloor.toLocaleString("en-US")} is above the $${rules.max_award_usd.toLocaleString("en-US")} the org can manage`);
  else if (o.awardCeiling !== null && o.awardCeiling < rules.min_award_usd)
    drop("award_size", `Largest award $${o.awardCeiling.toLocaleString("en-US")} is below the $${rules.min_award_usd.toLocaleString("en-US")} worth applying for`);
  else if (o.awardCeiling === null) flags.push("No award ceiling listed");

  // 4. Cost share
  if (o.costSharing === true && !rules.cost_share_ok) flags.push("Requires cost sharing or match");

  return { id: o.id, outcome: droppedBy ? "drop" : "pass", droppedBy, reasons, flags, daysToClose: days };
}
