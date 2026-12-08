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

export const RULE_ORDER = ["eligibility", "deadline", "award_size", "cost_share"] as const;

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
