# PivotPAC site analytics

Built December 11, 2026. The code lives in the private site repo (`pac-website`), branch
`claude/pivotpac-analytics-dashboard-bmqd7k`. Nothing is merged or deployed yet.

## Why

The assessments only wrote a row when someone reached results. Anyone who quit mid-quiz left
no trace, so there was no way to see which question lost them. There was also no record of
what people click.

## What it does

A dashboard at `/admin/analytics/`, behind the same owner sign-in as the leads page:

- **What to fix first.** Three callouts computed from the numbers, such as the question that
  loses the most people.
- **Where they quit.** Quit rate for each of the 12 questions, per assessment, with the median
  seconds spent on each one.
- **People who stopped mid-assessment.** Level, the question they stopped on, answers so far,
  time spent, device, city, and where they came from. If the same browser later shared contact
  details, the row shows who it is. CSV export.
- **Leads and how they found you.** First source, first page, visits and days to convert.
- Funnels, daily trend, top clicks, outbound clicks (Calendly first), pages, sources, UTM
  campaigns, devices, in-app browsers and locations.

![Overview, demo data](screens/overview.png)

![Where they quit, demo data](screens/where-they-quit.png)

Screenshots use generated demo data.

## Guardrails

- First party only. Events go to the site's own database. Nothing goes to an ad network or
  data broker.
- Never recorded: typed text before submit, raw IP addresses, raw user agents, full referrer
  URLs, query strings or cross-site IDs. Location stops at city level.
- Browsers that send Global Privacy Control or Do Not Track are never linked across visits.
- The signed-in owner and bots are not counted.
- Events older than about 13 months are deleted.
- The privacy policy was updated to say all of this. Counsel should review it before launch.

## To go live

1. Merge the branch.
2. Run `npm run db:migrate` against production once.
3. Sign in, then open `/admin/analytics/`.
