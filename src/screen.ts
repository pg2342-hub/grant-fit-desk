// Apply the org's hard rules to the latest pull. Writes data/screened.json (every verdict)
// and data/funnel.json (how many survive each rule, in order).

import { readFileSync, writeFileSync } from "node:fs";
import { screen, RULE_ORDER, type Verdict } from "./rules.ts";
import type { Opportunity } from "./grantsgov.ts";

const profile = JSON.parse(readFileSync("org/profile.json", "utf8"));
const opps: Opportunity[] = JSON.parse(readFileSync("data/opportunities.json", "utf8"));
const meta = JSON.parse(readFileSync("data/pull_meta.json", "utf8"));
const today = process.env.SCREEN_DATE ?? meta.pulledAt.slice(0, 10);

const verdicts: Verdict[] = opps.map((o) => screen(o, profile.rules, today));
const passed = verdicts.filter((v) => v.outcome === "pass");

let remaining = opps.length;
const steps = [{ step: "posted in the org's categories", count: remaining }];
for (const rule of RULE_ORDER) {
  remaining -= verdicts.filter((v) => v.droppedBy === rule).length;
  if (rule !== "cost_share") steps.push({ step: rule, count: remaining });
}

writeFileSync("data/screened.json", JSON.stringify(verdicts, null, 1));
writeFileSync(
  "data/funnel.json",
  JSON.stringify({ date: today, steps, passed: passed.length, flagged: passed.filter((v) => v.flags.length).length }, null, 2),
);
console.log(`screen ${today}: ${opps.length} pulled, ${passed.length} pass the hard rules`);
for (const s of steps) console.log(`  ${s.step.padEnd(32)} ${s.count}`);
