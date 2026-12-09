# grant-fit-desk

Live federal grant intake for a small nonprofit, delivered as an app built in Taskade.

Every weekday a GitHub Action pulls every posted opportunity in the org's funding categories from the public Grants.gov API, applies the org's hard rules in code (who may apply, time to write, award size), flags what a person must check (cost share, missing ceilings, vague eligibility), and sends only the survivors to a Taskade automation's webhook. Inside the app a Grant Screener agent reads each one against the org's own profile, scores fit from 0 to 5, names the matching program, the line in the notice that drove the score and what could stop the org late, and sets the record to Screened, Shortlisted or Passed. Anything that leaves the workspace waits for a person.

Results and every agent call: https://pranavgudise.dev/grant-fit-desk/

## First live run (2026-12-08 pull)

- 437 opportunities open in health, food and nutrition, income security and community development.
- The rules cut them to 19. Most of the cut is scope: 388 research or research-training grants, 15 placeholder notices with no program described, 3 foreign-assistance programs and 2 invitation-only rounds.
- The agent sent 7 to a program lead (score 3) and passed 12 (score 1), each with its reason. It passed all four survivors that no simple rule catches: work in Alaska, work with foreign militaries, a tribes-only program and a program for technology companies.
- Nothing scored 4 or 5, so no alert went out.
- What to change: three clinical-care grants and three grants that require a match still reached a program lead, because the rubric scores program fit and only notes the blocker. 13 of 19 reasons quote the record word for word; the other 6 quote lines that are not in the record the agent was sent.

## Run it yourself

```
npm test
npm run pull     # Grants.gov -> data/opportunities.json
npm run screen   # hard rules -> data/screened.json, data/funnel.json
TASKADE_WEBHOOK_URL=... npm run push   # or: npm run push -- --dry-run
python3 docs/build_page.py              # rebuild the results page
```

Node 22.18+ (runs TypeScript directly, no dependencies). Setting up the desk for a new organization: [docs/LAUNCH_GUIDE.md](docs/LAUNCH_GUIDE.md).

## Access, honestly

Board members get a sign-in portal, but when this was built (December 2026) Taskade's builder reported that it only enforces row-level access on the server when the row has an owner field holding a workspace member's identity. With a free-text assignment the portal's filter is a browser convenience, so the app should be published invite-only and kept free of anything board members should not read. The launch guide covers this.

## Data

- Opportunities: Grants.gov search2 and fetchOpportunity, public API, no key.
- The nonprofit (org/profile.json, org/knowledge.md) is synthetic, written for this demo. No real organization is described.
- data/agent_results.json holds the agent's score, reason and watch-outs for each record, copied from the Taskade project (two dashes replaced with commas).
- org/genesis_prompt.md is the prompt used to build the app in Taskade Genesis.
