# Phase 2: content automation

Started Dec 19, 2026, while Phase 1 is in device testing. Only work that can't change the
current pack goes in before Phase 1 exits: content added to the pool and `data/` only
reaches packs drafted from now on. The plan is the Phase 2 checklist in [SPEC.md](SPEC.md).

## Cloudflare clock (`worker/`)

A Worker with Cron Triggers starts `draft-pack` and `publish-pack` through GitHub's
`workflow_dispatch` API at the same Chicago times as the GitHub schedules (Thursday and
Saturday 5:37 pm, Friday and Sunday 9:17 am). Cron Triggers run in UTC, so each slot is
listed at both Central offsets and the Worker dispatches only when the Chicago clock
matches; daylight saving needs no edits. GitHub's schedules stay as the backup, and a double
start does nothing (the second run finds the draft made or the pack published).

Opening the Worker's URL shows the live pack from `status.json`; it answers 503 when the
last publish is more than 9 days old.

Tests: `node --test worker/index.test.mjs`.

### Setup (owner)

1. On GitHub: Settings → Developer settings → Fine-grained tokens → new token, repository
   access **InvaderFry/frontispiece only**, permission **Actions: Read and write**. Note the
   expiry date and renew it before then.
2. From `worker/`, deploy and store the token:

   ```bash
   npx wrangler deploy
   ```

   ```bash
   npx wrangler secret put GITHUB_TOKEN
   ```

3. Check: open the Worker's URL (shown by `deploy`), or trigger a cron from the Cloudflare
   dashboard (Workers → frontispiece-clock → Settings → Triggers) and watch the Actions tab.

Until the token is set, a cron firing fails in the Worker's log and the GitHub schedules
carry on as before.

## Content added

| Content | Phase 1 | Dec 19 |
| --- | --- | --- |
| Art | 72 works | 226 works |
| History | Dec 19 – Mar 4 | Dec 19 – Mar 25; the rest by the `import-history` workflow |

**Art.** 75 new searches in `pool/queries.json` (maps, woodcuts, birds, sea, night skies,
architecture, and artists beyond Dürer and Hiroshige: Callot, Hollar, Goya, Doré, Daumier,
Vallotton, Winslow Homer, Kuniyoshi, Kunisada). Of 196 works fetched, 15 were objects
(vessels, coins, a clock, sculpture) and 27 looked bad on e-ink after a contact-sheet review
(very dark paintings, near-blank sketches, framed photos, thin strips); those are in
`pool/skip.json`. The Art Institute's search returns every kind of object, so `build.py`
now keeps only flat works there (prints, drawings, paintings) by classification.

Unseen works now last about 17 more weekly packs (into mid-April). Themes:
japanese-prints 46, architecture 39, sea 37, astronomy 30, botanical 27, woodcuts 25,
winter 23, birds 20, macabre 18, maps 10 (several are 1909 Plan of Chicago plates).
The first maps pack (the twelfth, early March) fills its other two slots with general works.

**History.** Importing through this session's proxy runs at about one day a minute
(Wikimedia rate limits), so the rest goes through a new manual workflow:
Actions → **import-history** → Run (defaults: all 366 days, keeping days already saved).
`import_text check` now also validates every history day (ids, filing, attribution).
GitHub's runners are rate-limited too: the first run went past 55 minutes. The workflow
now stops the import at 90 minutes and commits the days it saved, so run it again until
every day is in (`import_text check` prints the count; 366 is complete).

Don't start `import-history` or `build-pool` within two hours of a Saturday or Thursday
evening run. Every workflow shares the `frontispiece-state` group, and GitHub keeps only one
*pending* run per group: while a long import holds the group, a newer queued run (a push's
`deploy-site`, say) cancels a waiting `publish-pack`. The Sunday backup would still publish.
