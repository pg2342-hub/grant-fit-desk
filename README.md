# grant-fit-desk

Live federal grant intake for a small nonprofit, delivered as an AI workspace app.

Every weekday a GitHub Action pulls every posted opportunity in the org's funding categories from the public Grants.gov API, applies the org's hard rules in code (who may apply, time to write, award size, cost share), and sends only the survivors to the workspace app's webhook. Inside the app an agent trained on the org's own documents scores fit, names the matching program and the catch, and moves each one to Shortlisted or Passed. Board members sign in and see only the opportunities assigned to them.

## Run it yourself

```
npm test
npm run pull     # Grants.gov -> data/opportunities.json
npm run screen   # hard rules -> data/screened.json, data/funnel.json
TASKADE_WEBHOOK_URL=... npm run push   # or: npm run push -- --dry-run
```

Node 22.18+ (runs TypeScript directly, no dependencies).

## Data

- Opportunities: Grants.gov search2 and fetchOpportunity, public API, no key.
- The nonprofit (org/profile.json, org/knowledge.md) is synthetic, written for this demo.
