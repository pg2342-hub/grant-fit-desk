import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { screen } from "../src/rules.ts";
import { isoDate, normalise } from "../src/grantsgov.ts";

const rules = JSON.parse(readFileSync(new URL("../org/profile.json", import.meta.url), "utf8")).rules;
const base = {
  id: "1", number: "X-1", title: "t", agency: "HHS", status: "posted", postedDate: "2026-11-01",
  closeDate: "2027-02-01", awardCeiling: 500000, awardFloor: 100000, estimatedFunding: 5e6, expectedAwards: 10,
  applicantTypes: [{ id: "12", description: "Nonprofits having a 501(c)(3) status" }], categories: ["HL"],
  costSharing: false, description: "", url: "",
};
const today = "2026-12-08";

test("a plain eligible opportunity passes with no flags", () => {
  const v = screen(base, rules, today);
  assert.equal(v.outcome, "pass");
  assert.deepEqual(v.flags, []);
  assert.equal(v.daysToClose, 55);
});

test("government-only eligibility is dropped with the listed types", () => {
  const v = screen({ ...base, applicantTypes: [{ id: "00", description: "State governments" }] }, rules, today);
  assert.equal(v.droppedBy, "eligibility");
  assert.match(v.reasons[0], /State governments/);
});

test("'Others (see text)' passes but is flagged", () => {
  const v = screen({ ...base, applicantTypes: [{ id: "25", description: "Others" }] }, rules, today);
  assert.equal(v.outcome, "pass");
  assert.match(v.flags.join(), /confirm nonprofits/);
});

test("too little time to write is dropped", () => {
  const v = screen({ ...base, closeDate: "2026-12-20" }, rules, today);
  assert.equal(v.droppedBy, "deadline");
});

test("awards too large to manage or too small to bother are dropped", () => {
  assert.equal(screen({ ...base, awardFloor: 2_000_000, awardCeiling: 5_000_000 }, rules, today).droppedBy, "award_size");
  assert.equal(screen({ ...base, awardFloor: null, awardCeiling: 10_000 }, rules, today).droppedBy, "award_size");
});

test("cost share and missing data become flags, not drops", () => {
  const v = screen({ ...base, costSharing: true, closeDate: null, awardCeiling: null }, rules, today);
  assert.equal(v.outcome, "pass");
  assert.equal(v.flags.length, 3);
});

test("the first failing rule is the one recorded", () => {
  const v = screen({ ...base, applicantTypes: [{ id: "00", description: "State governments" }], closeDate: "2026-12-01" }, rules, today);
  assert.equal(v.droppedBy, "eligibility");
  assert.equal(v.reasons.length, 2);
});

test("Grants.gov date formats normalise to ISO", () => {
  assert.equal(isoDate("01152027"), "2027-01-15");
  assert.equal(isoDate("1/5/2027"), "2027-01-05");
  assert.equal(isoDate("2027-01-15"), "2027-01-15");
  assert.equal(isoDate(""), null);
});

test("normalise reads synopsis fields and strips HTML", () => {
  const o = normalise(
    { id: "9", number: "N-9", title: "T", agency: "CDC" },
    { synopsis: { responseDate: "03012027", awardCeiling: "$250,000", awardFloor: "0", applicantTypes: [{ id: "12", description: "Nonprofits" }], costSharing: false, synopsisDesc: "<p>Hello&nbsp;<b>world</b></p>" } },
  );
  assert.equal(o.closeDate, "2027-03-01");
  assert.equal(o.awardCeiling, 250000);
  assert.equal(o.awardFloor, null);
  assert.equal(o.costSharing, false);
  assert.equal(o.description, "Hello world");
});

test("research, placeholder, international and invitation-only notices are out of scope", () => {
  assert.equal(screen({ ...base, title: "Dissemination Research in Health (R01 Clinical Trial Optional)" }, rules, today).droppedBy, "scope");
  assert.equal(screen({ ...base, agency: "National Institutes of Health" }, rules, today).droppedBy, "scope");
  assert.equal(screen({ ...base, number: "RFA-DP-18-000", title: "RFA-DP-18-000" }, rules, today).droppedBy, "scope");
  assert.equal(screen({ ...base, number: "PAR-27-010", title: "National Produce Safety Partnership Program" }, rules, today).outcome, "pass");
  assert.equal(screen({ ...base, agency: "U.S. Mission to Morocco" }, rules, today).droppedBy, "scope");
  assert.equal(screen({ ...base, title: "FY 2026 Invited to Apply Program" }, rules, today).droppedBy, "scope");
  assert.equal(screen({ ...base, title: "Community Health Worker Training (CHWT)" }, rules, today).outcome, "pass");
});
