#!/usr/bin/env python3
"""Build docs/index.html from the latest pull.

Reads data/opportunities.json, data/screened.json, data/funnel.json and, when present,
data/agent_results.json (what the Taskade agent decided for each opportunity it received).
Run from the repo root:  python3 docs/build_page.py
Then run demo_chrome.py from pg2342-hub/build-standards on docs/index.html.
"""
import html
import json
import os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name, default=None):
    p = os.path.join(ROOT, "data", name)
    if not os.path.exists(p):
        return default
    with open(p) as f:
        return json.load(f)


opps = {o["id"]: o for o in load("opportunities.json")}
verdicts = load("screened.json")
funnel = load("funnel.json")
meta = load("pull_meta.json", {})
agent = {a["id"]: a for a in load("agent_results.json", [])}
e = html.escape

RULE_LABEL = {
    "posted": "Open, four categories",
    "scope": "In scope (no research, placeholders, foreign or invite-only)",
    "eligibility": "Not closed to nonprofits",
    "deadline": "21 or more days to prepare",
    "award_size": "Award range overlaps $25K to $1.5M",
}
DROP_LABEL = {
    "scope": "Out of scope",
    "eligibility": "Not open to nonprofits",
    "deadline": "Too little time",
    "award_size": "Wrong award size",
}
FIT_LABEL = {"pursue": "SHORTLIST", "consider": "ASK LEAD", "skip": "PASS"}


def money(v):
    if v is None:
        return "not listed"
    if v >= 1_000_000:
        s = f"{v / 1_000_000:.2f}".rstrip("0").rstrip(".")
        return f"${s}M"
    if v >= 1000:
        return f"${round(v / 1000):,}K"
    return f"${v:,}"


passed = [v for v in verdicts if v["outcome"] == "pass"]
passed.sort(key=lambda v: opps[v["id"]]["closeDate"] or "9999")
drops = [v for v in verdicts if v["outcome"] == "drop"]
drop_counts = Counter(v["droppedBy"] for v in drops)
has_agent = bool(agent) and all(v["id"] in agent for v in passed)
fit_counts = Counter(agent[v["id"]]["fit"] for v in passed) if has_agent else Counter()

# ---------- tiles ----------
tiles, details = [], []
for i, v in enumerate(passed, 1):
    o = opps[v["id"]]
    a = agent.get(v["id"])
    rule_badge = "FLAGGED" if v["flags"] else "CLEAR"
    rule_cls = "part" if v["flags"] else "go"
    fit = a["fit"] if a else ""
    agent_cls = {"pursue": "go", "consider": "part", "skip": "nogo"}.get(fit, "")
    close_txt = f'Closes {o["closeDate"]} · {v["daysToClose"]} days' if o["closeDate"] else "No close date"
    fl, ce = o["awardFloor"], o["awardCeiling"]
    close_dd = f'{o["closeDate"]} ({v["daysToClose"]} days)' if o["closeDate"] else "No close date listed"
    award_txt = (f"{money(fl)} to {money(ce)}" if fl and ce else f"up to {money(ce)}" if ce else f"from {money(fl)}" if fl else "Amounts not listed")
    tiles.append(
        f'<button type="button" class="tile" data-i="{i}" data-fit="{fit}" aria-controls="detail" '
        f'aria-label="{e(o["number"])}: {e(o["title"])}">'
        f'<span class="tnum">{e(o["number"])}</span>'
        f'<span class="ttl">{e(o["title"])}</span>'
        f'<span class="tmeta">{close_txt} · {"up to " + money(o["awardCeiling"]) if o["awardCeiling"] else "ceiling not listed"}</span>'
        f'<span class="badge r {rule_cls}">{rule_badge}</span>'
        + (f'<span class="badge a {agent_cls}">{FIT_LABEL[fit]} · {a["score"]}/5</span>' if a else "")
        + "</button>"
    )
    flags = "".join(f"<li>{e(f)}</li>" for f in v["flags"]) or "<li>No flags</li>"
    np_types = [t for t in o["applicantTypes"] if t["id"] in ("12", "13", "25", "99")]
    short = {"12": "501(c)(3) nonprofits", "13": "other nonprofits", "25": "others (see notice text)", "99": "unrestricted"}
    elig = ", ".join(short[t["id"]] for t in np_types)
    rest = len(o["applicantTypes"]) - len(np_types)
    if rest > 0:
        elig += f", plus {rest} other applicant type{'s' if rest > 1 else ''}"
    agent_html = ""
    if a:
        agent_html = (
            f'<div class="agread"><h4>Agent read <span class="badge {agent_cls}">{FIT_LABEL[fit]} · {a["score"]}/5</span></h4>'
            f'<p>{e(a["reason"])}</p>'
            + (f'<p><b>Watch out for:</b> {e(a["watch"])}</p>' if a.get("watch") else "")
            + ('' if a.get("quotes_in_record", True) else '<p class="qwarn">The quoted line is not in the Grants.gov record the agent was sent. It may come from the full notice; check before relying on it.</p>')
            + (f'<p class="act"><b>What it did:</b> {e(a["action"])}</p>' if a.get("action") else "")
            + "</div>"
        )
    details.append(
        f'<template id="d{i}"><h3>{e(o["title"])}</h3>'
        f'<p class="dm"><span class="n">{e(o["number"])}</span> · {e(o["agency"])}</p>'
        f'<dl><dt>Closes</dt><dd>{close_dd}</dd>'
        f'<dt>Award</dt><dd>{award_txt}'
        + (f', about {o["expectedAwards"]} award{"s" if o["expectedAwards"] != 1 else ""}' if o.get("expectedAwards") else "")
        + f'</dd><dt>Who can apply</dt><dd>{elig}</dd></dl>'
        f'<h4>Rule flags</h4><ul>{flags}</ul>{agent_html}'
        f'<p><a href="{e(o["url"])}">Open on Grants.gov</a></p></template>'
    )

# ---------- funnel svg (bar widths to scale) ----------
steps = funnel["steps"]
W, ROW, LBL = 640, 46, 0
top = steps[0]["count"]
bars = []
for k, s in enumerate(steps):
    w = max(2, round(560 * s["count"] / top, 1))
    y = k * ROW
    bars.append(
        f'<g transform="translate(0,{y})"><text x="0" y="13" class="fl">{e(RULE_LABEL[s["step"]])}</text>'
        f'<rect x="0" y="20" width="{w}" height="16" rx="3" class="{"fb" if k == 0 else "fk"}"/>'
        f'<text x="{w + 8}" y="33" class="fn">{s["count"]}</text></g>'
    )
if has_agent:
    y = len(steps) * ROW
    sent = fit_counts["pursue"] + fit_counts["consider"]
    w = max(2, round(560 * sent / top, 1))
    bars.append(
        f'<g transform="translate(0,{y})"><text x="0" y="13" class="fl">Agent sends to a person (score 3 or more)</text>'
        f'<rect x="0" y="20" width="{w}" height="16" rx="3" class="fa"/>'
        f'<text x="{w + 8}" y="33" class="fn">{sent}</text></g>'
    )
H = (len(steps) + (1 if has_agent else 0)) * ROW
svg = (
    f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Funnel: '
    + ", ".join(f'{RULE_LABEL[s["step"]]} {s["count"]}' for s in steps)
    + f'" class="funnel">{"".join(bars)}</svg>'
)

# ---------- dropped table ----------
rows = []
for v in sorted(drops, key=lambda v: (list(DROP_LABEL).index(v["droppedBy"]), opps[v["id"]]["number"])):
    o = opps[v["id"]]
    rows.append(
        f'<tr data-tier="{v["droppedBy"]}"><td class="n">{e(o["number"])}</td><td class="tx">{e(o["title"])}'
        f'<div class="ch">{e(o["agency"])}</div></td><td>{e(DROP_LABEL[v["droppedBy"]])}</td>'
        f'<td class="why2">{e(v["reasons"][0])}</td></tr>'
    )
seg = (
    f'<button type="button" role="radio" aria-checked="true" data-t="all">All&nbsp; <span>{len(drops)}</span></button>'
    + "".join(
        f'<button type="button" role="radio" aria-checked="false" data-t="{k}">{lab}&nbsp; <span>{drop_counts[k]}</span></button>'
        for k, lab in DROP_LABEL.items() if drop_counts[k]
    )
)

state_seg = ""
summary_agent = ""
if has_agent:
    state_seg = (
        '<div class="seg" role="radiogroup" aria-label="Which pass to show" id="state">'
        '<button type="button" role="radio" aria-checked="false" data-s="rules">After the rules&nbsp; <span>code only</span></button>'
        '<button type="button" role="radio" aria-checked="true" data-s="agent">After the agent&nbsp; <span>in Taskade</span></button></div>'
    )
    summary_agent = (
        f'<div class="sum a"><b>{fit_counts["pursue"]}</b><span>shortlisted (score 4 or 5)</span></div>'
        f'<div class="sum a"><b>{fit_counts["consider"]}</b><span>sent to a program lead</span></div>'
        f'<div class="sum a"><b>{fit_counts["skip"]}</b><span>passed, with a reason</span></div>'
    )

flagged = sum(1 for v in passed if v["flags"])
sc = Counter(v["reasons"][0].split(";")[0].split(" (")[0] for v in drops if v["droppedBy"] == "scope")
scope_txt = (f'{drop_counts["scope"]} dropped, of which {sc.get("Research or research-training grant", 0)} are research or research-training grants, '
             f'{sc.get("Placeholder notice: the title is only its number and no program is described", 0)} are placeholder notices with no program described, '
             f'{sc.get("International program", 0)} are foreign-assistance programs and {sc.get("Invitation-only round", 0)} are invitation-only')
pulled = meta.get("pulledAt", funnel["date"])[:10]

agent_para = ""
findings = ""
if has_agent:
    agent_para = (
        f'<p class="note">The agent then read all {len(passed)} against the org profile in Taskade: '
        f'{fit_counts["pursue"]} shortlisted, {fit_counts["consider"]} sent to a program lead and {fit_counts["skip"]} passed, '
        "each with its reason on the record. Select any tile above to read it.</p>"
    )
    ag = [agent[v["id"]] for v in passed]
    match_to_lead = [a["number"] for a in ag if a["fit"] == "consider" and any("Requires cost sharing" in f for f in next(v for v in passed if v["id"] == a["id"])["flags"])]
    quotes_ok = sum(1 for a in ag if a.get("quotes_in_record"))
    clinical = [a["number"] for a in ag if a["fit"] == "consider" and a["number"].startswith(("HRSA-27-006", "HRSA-27-007", "PA-FPH"))]
    findings = f"""
  <h2 id="agent">What the agent got right, and what to change</h2>
  <ul class="find">
    <li><b>It passed the four planted misfits.</b> Four opportunities were left in on purpose because no simple rule catches them: work in Alaska, work with foreign militaries, a tribes-only program and a program for technology companies. The agent passed all four and named the line that rules each one out. It also passed state-agency-only food safety programs and other work outside the org's programs.</li>
    <li><b>It was generous on clinical care.</b> {len(clinical)} grants whose core activity is delivering health care (two Health Center Program competitions and Title X family planning) got a 3 and went to a program lead, even though the agent itself noted the org provides no clinical care. The rubric gives a 3 to anything that would need a new partner, and the agent counted partner clinics as that partner. A sharper rubric line: if the core activity is clinical care, score 1.</li>
    <li><b>{len(match_to_lead)} grants that require cost share or a match still went to a program lead.</b> The rubric scores program fit, so the agent wrote the match into Watch Out For instead of passing. Grants.gov only says whether a match is required, not whether in-kind counts, so the choice is to drop all of them in the rules or keep sending them to a person on purpose.</li>
    <li><b>{quotes_ok} of {len(passed)} reasons quote the record word for word.</b> The other {len(passed) - quotes_ok} quote lines that are not in the Grants.gov record the agent was sent. They may come from the full notice, but nothing on the record shows it, so those tiles are marked for a person to check.</li>
    <li><b>Nothing scored 4 or 5, so no alert went out.</b> No grant open on {e(pulled)} funds a program the org already runs for the people it already serves.</li>
  </ul>"""

page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Grant Fit Desk</title>
<meta name="description" content="Every open federal grant in four categories, pulled from Grants.gov, cut from {top} to {len(passed)} by a nonprofit's hard rules, then read by an agent in a Taskade app.">
<style>
.head{{padding:8px 0 0}}
.head h1{{margin:40px 0 14px}}
.head .lead{{max-width:40em}}
.verdict{{margin:36px 0 0;border:1px solid var(--rule);border-radius:16px;background:#f7f7f5;overflow:hidden}}
.vhead{{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:12px 24px;padding:18px 24px;border-bottom:1px solid var(--rule)}}
.vhead h2{{all:unset;font:300 22px/1.2 var(--serif)}}
.vhead .seg{{margin:0}}
.sums{{display:flex;flex-wrap:wrap;gap:10px 36px;padding:18px 24px;border-bottom:1px solid var(--rule-soft)}}
.sum b{{display:block;font:300 40px/1 var(--serif);font-variant-numeric:tabular-nums}}
.sum span{{display:block;color:var(--ink-2);font-size:13px;margin-top:4px}}
.board-wrap{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,22em);gap:0}}
.board{{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:10px;padding:18px 24px}}
.tile{{all:unset;box-sizing:border-box;display:flex;flex-direction:column;gap:6px;padding:12px 14px;border:1px solid var(--rule);border-radius:12px;background:var(--paper);cursor:pointer;transition:transform .2s var(--ease),box-shadow .2s}}
.tile:hover,.tile:focus-visible,.tile[aria-pressed=true]{{transform:translateY(-2px);box-shadow:0 6px 14px -8px rgb(27 26 23/.5)}}
.tile[aria-pressed=true]{{border-color:var(--ink);background:var(--paper)!important;color:var(--ink)!important}}
.tile:focus-visible{{outline:2px solid var(--ink);outline-offset:2px}}
.tnum{{font:400 12px/1.2 var(--mono);color:var(--ink-2);overflow-wrap:anywhere}}
.ttl{{font:500 14px/1.3 var(--sans);display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}}
.tmeta{{font-size:12px;color:var(--ink-2)}}
.badge{{align-self:flex-start;display:inline-flex;align-items:center;min-height:24px;padding:0 10px;border-radius:999px;font:500 11px/1 var(--mono);letter-spacing:.06em;border:1px solid var(--rule)}}
.badge.go{{background:var(--green-wash);color:var(--green);border-color:var(--green-wash)}}
.badge.part{{background:repeating-linear-gradient(135deg,var(--paper) 0 4px,#ecebe6 4px 8px);color:var(--ink)}}
.badge.nogo{{background:var(--ink);color:var(--paper);border-color:var(--ink)}}
.verdict[data-s=agent] .badge.r{{display:none}}
.verdict[data-s=rules] .badge.a,.verdict[data-s=rules] .sum.a{{display:none}}
.detail{{border-left:1px solid var(--rule);padding:18px 24px;background:var(--paper);font-size:14px}}
.detail h3{{margin:0 0 6px;font:300 20px/1.25 var(--serif)}}
.detail h4{{margin:14px 0 4px;font:500 13px/1.3 var(--sans);display:flex;gap:8px;align-items:center}}
.detail .dm{{margin:0;color:var(--ink-2)}}
.detail dl{{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin:12px 0 0}}
.detail dt{{color:var(--ink-2)}}.detail dd{{margin:0}}
.detail ul{{margin:0;padding-left:18px}}
.detail .qwarn{{border:1px solid var(--ink);border-radius:8px;padding:6px 10px;font-size:13px}}
.detail .agread{{margin-top:12px;padding-top:4px;border-top:1px solid var(--rule-soft)}}
.detail .qwarn{{border:1px solid var(--ink);border-radius:8px;padding:6px 10px;font-size:13px}}
.verdict[data-s=rules] .detail .agread,.verdict[data-s=rules] .la,.verdict[data-s=agent] .lr{{display:none}}
.legend{{display:flex;flex-wrap:wrap;gap:6px 20px;padding:14px 24px;border-top:1px solid var(--rule);color:var(--ink-2);font-size:13px}}
.layout{{display:grid;grid-template-columns:minmax(0,1fr) 270px;gap:56px;align-items:start;margin-top:8px}}
.side{{position:sticky;top:24px;margin-top:64px;display:grid;gap:22px;font-size:14px;color:var(--ink-2)}}
.side h3{{margin:0 0 6px;font:500 13px/1.3 var(--sans);color:var(--ink)}}
.side p{{margin:0}}
.side nav a{{display:block;padding:5px 0;color:var(--ink-2);text-decoration:none;border-bottom:1px solid var(--rule-soft)}}
.side nav a:hover{{color:var(--ink)}}
.side pre{{font-size:12px;margin:6px 0 0;white-space:pre-wrap}}
.point{{font-size:17px;max-width:40em;margin:0}}
.note{{color:var(--ink-2);font-size:15px;max-width:44em;margin-top:14px}}
.seg{{display:flex;width:fit-content;max-width:100%;flex-wrap:wrap;gap:2px;padding:3px;border:1px solid var(--rule);border-radius:999px;margin:0 0 16px;background:#f7f7f5}}
.seg button{{min-height:34px;padding:0 14px;border:0;border-radius:999px;background:transparent;color:var(--ink-2);font:500 14px/1 var(--sans);cursor:pointer}}
.seg button span{{font-weight:400;opacity:.8}}
.seg button[aria-checked=true]{{background:var(--ink);color:var(--paper)}}
.n{{font-family:var(--mono);font-size:13px}}
.tx{{max-width:340px}}.ch{{font-size:13px;color:var(--ink-2);margin-top:4px}}
.why2{{font-size:13px;color:var(--ink-2);max-width:260px}}
.find{{max-width:44em;padding-left:18px}}.find li{{margin:0 0 10px}}
.funnel{{width:100%;max-width:640px;height:auto;overflow:visible;margin-top:8px}}
.funnel .fl{{font:400 13px var(--sans);fill:var(--ink-2)}}
.funnel .fn{{font:400 13px var(--mono);fill:var(--ink);font-variant-numeric:tabular-nums}}
.funnel .fb{{fill:#d9d8d2}}.funnel .fk{{fill:var(--ink)}}.funnel .fa{{fill:var(--green)}}
.flow{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;margin-top:8px}}
.flow div{{border:1px solid var(--rule);border-radius:12px;padding:14px;background:#f7f7f5;font-size:14px}}
.flow b{{display:block;font:300 18px/1.2 var(--serif);margin-bottom:6px}}
details.drops{{margin-top:8px}}
details.drops summary{{cursor:pointer;font-weight:500;margin-bottom:12px}}
.scroll{{overflow-x:auto}}
@media (max-width:1000px){{
 .layout{{grid-template-columns:minmax(0,1fr);gap:0}}
 .side{{position:static;margin-top:48px}}
 .board-wrap{{grid-template-columns:minmax(0,1fr)}}
 .detail{{border-left:0;border-top:1px solid var(--rule)}}
 .flow{{grid-template-columns:1fr 1fr}}
}}
@media (max-width:640px){{.vhead .seg{{width:100%}}.vhead .seg button{{flex:1;padding:0 8px}}.vhead .seg button span{{display:none}}.vhead,.sums,.board,.detail,.legend{{padding-left:16px;padding-right:16px}}.board{{grid-template-columns:1fr}}.flow{{grid-template-columns:1fr}}.tx{{max-width:none}}}}
@media (prefers-reduced-motion:reduce){{.tile{{transition:none}}}}
</style></head><body><main>

<div class="head">
<h1>Grant Fit Desk</h1>
<p class="lead">Every weekday it pulls every open federal grant in health, food and nutrition, income security and community development from Grants.gov, drops the ones a small community health nonprofit cannot apply for, in time or at its size, and sends the rest into an app built in Taskade, where an agent reads each one against the org's profile, updates the record and flags strong fits for staff.</p>
</div>

<section class="verdict" id="result" data-s="{'agent' if has_agent else 'rules'}" aria-labelledby="verdict-h">
  <div class="vhead"><h2 id="verdict-h">Pull of {e(pulled)}: {top} open, {len(passed)} pass the rules</h2>{state_seg}</div>
  <div class="sums">
    <div class="sum"><b>{top}</b><span>open on Grants.gov</span></div>
    <div class="sum"><b>{len(passed)}</b><span>pass the hard rules</span></div>
    <div class="sum"><b>{flagged}</b><span>of those carry a flag</span></div>
    {summary_agent}
  </div>
  <div class="board-wrap">
    <div class="board" role="group" aria-label="Opportunities that passed the rules">{''.join(tiles)}</div>
    <div class="detail" id="detail" aria-live="polite"></div>
  </div>
  <div class="legend"><span>Sorted by closing date. Select a tile to read it.</span><span class="lr">CLEAR: no rule flags</span><span class="lr">FLAGGED: passes, with something a person must check</span><span class="la">SHORTLIST: agent score 4 or 5</span><span class="la">ASK LEAD: score 3</span><span class="la">PASS: score 0 to 2</span></div>
</section>
{''.join(details)}

<div class="layout">
<div class="content">
  <h2 id="why">Why it matters</h2>
  <p class="point">A small nonprofit cannot read {top} open funding notices, and most of them were never meant for it. Hard rules that never change (who can apply, how much time, how big an award) belong in code, which is cheap and easy to check. The judgment calls, like whether a program fits or whether a remote eligibility clause rules the org out, are what the agent is for.</p>

  <h2 id="funnel">Where the {top} went</h2>
  {svg}
  <p class="note">Bars are drawn to scale against the {top} open. Most of the cut is scope: {scope_txt}. Rules run in a fixed order, so each opportunity is counted once, at the first rule it fails.</p>
  {agent_para}
  {findings}

  <h2 id="how">How it runs</h2>
  <div class="flow">
    <div><b>1. Pull</b>A GitHub Action calls the public Grants.gov search2 and fetchOpportunity endpoints every weekday at 13:17 UTC. No key needed.</div>
    <div><b>2. Screen</b>Four drop rules and three flags in plain TypeScript, tested: drop what the org cannot apply for, flag cost share, missing ceilings and vague eligibility.</div>
    <div><b>3. Hand off</b>Survivors post to a Taskade flow's webhook, one flat record each. Records already sent are never sent twice.</div>
    <div><b>4. Agent</b>A Taskade agent with the org profile as knowledge scores fit, updates the record and alerts staff. Anything that leaves the org waits for a person.</div>
  </div>

  <h2 id="dropped">Every dropped opportunity</h2>
  <details class="drops"><summary>Show all {len(drops)}, with the rule that dropped each</summary>
  <div class="seg" role="radiogroup" aria-label="Filter by rule" id="dseg">{seg}</div>
  <div class="scroll"><table class="t" id="cases"><thead><tr><th>Number</th><th>Opportunity</th><th>Dropped by</th><th>Why</th></tr></thead><tbody>
  {''.join(rows)}
  </tbody></table></div></details>
</div>

<aside class="side" aria-label="About this build">
  <nav aria-label="On this page"><a href="#result">Result</a><a href="#why">Why it matters</a><a href="#funnel">Where the {top} went</a>{'<a href="#agent">What the agent got right</a>' if has_agent else ''}<a href="#how">How it runs</a><a href="#dropped">Every dropped opportunity</a></nav>
  <div><h3>Data</h3><p>Opportunities are live from the public Grants.gov API, pulled {e(pulled)}. The nonprofit is synthetic: a made-up Phoenix community health org written for this demo. No real organization is described. The agent's scores, reasons and watch-outs are copied from the Taskade project; two dashes were replaced with commas. Quotes in a reason are checked against the record the agent was sent; watch-out text is not checked.</p></div>
  <div><h3>Run it yourself</h3><p>Node 22.18 or later, no dependencies.</p><pre>npm test
npm run pull
npm run screen
TASKADE_WEBHOOK_URL=... npm run push</pre></div>
  <div><a class="pill" href="https://github.com/pg2342-hub/grant-fit-desk">Code on GitHub</a></div>
</aside>
</div>
</main>
<script>
const res=document.getElementById('result'),det=document.getElementById('detail'),tiles=[...document.querySelectorAll('.tile')];
function show(t){{tiles.forEach(x=>x.setAttribute('aria-pressed',String(x===t)));det.innerHTML=document.getElementById('d'+t.dataset.i).innerHTML;}}
tiles.forEach(t=>t.addEventListener('click',()=>{{show(t);if(innerWidth<1000)det.scrollIntoView({{behavior:'smooth',block:'start'}});}}));
if(tiles.length)show(tiles[0]);
document.querySelectorAll('#state button').forEach(b=>b.addEventListener('click',()=>{{
 document.querySelectorAll('#state button').forEach(x=>x.setAttribute('aria-checked',String(x===b)));res.dataset.s=b.dataset.s;}}));
const ds=[...document.querySelectorAll('#dseg button')];
ds.forEach(b=>b.addEventListener('click',()=>{{ds.forEach(x=>x.setAttribute('aria-checked',String(x===b)));
 const t=b.dataset.t;document.querySelectorAll('#cases tbody tr').forEach(r=>r.hidden=!(t==='all'||r.dataset.tier===t));}}));
</script></body></html>
"""
with open(os.path.join(ROOT, "docs", "index.html"), "w") as f:
    f.write(page)
print(f"docs/index.html: {top} posted, {len(passed)} passed, agent results {'in' if has_agent else 'pending'}")
