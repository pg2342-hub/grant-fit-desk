# Launch guide: a grants desk for one nonprofit

This guide stands up Grant Fit Desk for a new organization: a daily Grants.gov pull, the org's hard rules in code, and a Taskade app where an agent screens what survives. Plan on one working session with the grants lead, then a week of review before anyone relies on it.

## What you need before you start

| Item | Who has it | Notes |
|---|---|---|
| A Taskade workspace on a paid plan | The org | Agents and automations run on plan credits; building the app with Genesis used most of a Pro plan's daily credits, so build on one day and start screening the next |
| The org's basics | Grants lead | Legal status, SAM.gov registration, budget, staff, programs, who they serve, where |
| Hard limits | Grants lead + finance | Smallest and largest award worth applying for, days needed to write an application, whether the org can cover a cost match |
| A GitHub account | Whoever runs the pull | Free Actions minutes are plenty; the job runs a few minutes a day |

## Step 1. Write the org profile (30 minutes)

Fill in `org/profile.json` and `org/knowledge.md` with the grants lead. The profile holds the rules code applies; the knowledge document is what the agent reads.

- **Eligible applicant codes.** Grants.gov codes for the org's status. A 501(c)(3) is `12`; keep `25` (others, see text) and `99` (unrestricted) so vague notices reach a person instead of being dropped.
- **Days to prepare.** Ask how long their last real application took, then add a week. 21 days is the default.
- **Award range.** Below the floor the reporting costs more than the grant; above the ceiling the org cannot absorb it.
- **Cost share.** If finance cannot cover a match, leave `cost_share_ok` false. Matches are flagged, not dropped, because some can be met in kind.
- **Not a fit.** In the knowledge document, list the work the org will never take on (clinical care, research, capital projects). This is the part the agent uses most.

## Step 2. Run the rules once, before any agent sees anything

```
npm test
npm run pull
npm run screen
```

Read `data/funnel.json` with the grants lead. If the survivors include things they would never apply for, tighten the profile and rerun; if they know of a grant that was dropped, find it in `data/screened.json` and read the reason. Do not move on until the grants lead agrees with what the rules drop.

## Step 3. Build the app in Taskade

Build it with Genesis from the prompt in `org/genesis_prompt.md`. It has:

- **Opportunities**, a project with one row per opportunity and fields for fit score, matching program, why, watch out for, next step and status.
- **Organization Documents**, holding the knowledge document from Step 1.
- **Grant Screener**, an agent trained on that document with the instructions in `org/agent-instructions.md`.
- **New Grant Webhook Screening**, an automation that starts on "Webhook Received", creates the record and asks the agent to screen it.
- **Board portal**, a sign-in page that shows each board member the opportunities assigned to them.

Two things to set before anyone outside staff signs in:

- **Who can enter.** Publish the app as invite-only and add board members by email. That limits who can open the app at all.
- **Which rows each person sees.** When this was built (December 2026), Taskade's builder reported that it enforces row-level access on the server only when the row has an owner field that holds a workspace member's identity. A free-text "Assigned Board Member" field is only filtered in the browser, which is a convenience, not a security boundary. Use a member field for the assignment, or keep anything sensitive out of the project until it is one.

The Grant Screener should be private (no public chat link). The builder also reported that signed-in workspace members can still chat with a private agent, so keep documents the whole team should not read out of its knowledge.

Before any real data, post one record to the webhook and open the row it created. On our first run every field came through blank because the automation read the wrong paths; the fix was to map each field from `trigger.body.<key>`.

Then copy the automation's webhook URL into the GitHub repo secret `TASKADE_WEBHOOK_URL`. The daily job sends only records it has not sent before.

## Step 4. Set what the agent may do alone

Agree this with the executive director and write it into the agent's instructions. Also write down what can never score above 1 for this org. On our first run the agent gave a 3 to three grants whose core activity is clinical care, because it counted partner clinics as the new partner the rubric allows for; a line like "if the core activity is clinical care, score 1" fixes that.


| The agent does on its own | A person does |
|---|---|
| Scores fit, fills the fields, sets status to Screened, Shortlisted or Passed | Anything that leaves the workspace: emailing a funder, registering, submitting, a letter of intent |
| Posts an internal note when a record scores 4 or 5 | Changing any field that came from Grants.gov |
| | Moving a record to Applying |

## Step 5. First week: review every call

For five weekdays the grants lead reads every record the agent screened and marks each call right or wrong. Track three numbers:

- **Missed fits.** Records the agent passed that the lead would have shortlisted. Any miss means the knowledge document is missing something; fix it there, not in the prompt.
- **Wasted reads.** Records the agent shortlisted that the lead passed on in under a minute.
- **Quotes.** Every reason should quote the notice. Check that each quote is in the record the agent was sent; on our first run 6 of 19 were not, and those calls need a person before anyone relies on them.
- **Time to first look.** Hours from posting on Grants.gov to a person reading the record.

Go live (the lead reads only Shortlisted records) when a week has no missed fits.

## When something breaks

| Symptom | Likely cause | Fix |
|---|---|---|
| No new records for two weekdays | The Action failed, or Grants.gov changed a field | Check the Actions log; the tests catch most field changes |
| Records arrive with no score | Daily plan credits ran out | Lower `PUSH_LIMIT` or raise the plan; records stay and can be rescreened |
| The agent scores something it cannot know | The notice summary is thin | It should score 0 and say so; if it guesses, add that example to the instructions |
| A grant the org wanted never arrived | A hard rule dropped it | Find its reason in `data/screened.json` and decide whether the rule or the profile is wrong |
