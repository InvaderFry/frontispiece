# Phase 2: content automation

Started Dec 19, 2026, while Phase 1 is in device testing. Only work that can't change the
current pack goes in before Phase 1 exits: content added to the pool and `data/` only
reaches packs drafted from now on. The plan is the Phase 2 checklist in [SPEC.md](SPEC.md).

## Progress (Dec 20)

| Item | State |
| --- | --- |
| Cloudflare clock | **Paused Dec 23** (triggers removed; GitHub's schedules run alone, see below). Deployed and verified with a real dispatch; status page caches its GitHub check and shows the last dispatch |
| Publishing reliability | Two outside reviews answered (below); rollback picks the artifact that matches the live site; repairs need a whole manifest |
| Art | 2,000 works (Art Institute 485, Cleveland 870, Library of Congress 167 maps, Project Gutenberg 139, National Gallery of Art 333, Met 6), every batch contact-sheet reviewed; wrong theme tags corrected per work; first repeat in the Oct 15, 2028 pack |
| Themes | All 43 themed packs in 110 simulated weeks at Standard kept their labels and no artist exceeded two works per pack (all nine December 2027 and 2028 winter packs 21 of 21); holiday works are kept in reserve all year, and a holiday pack may reuse 6-week-old theme works to keep its label |
| Quotes | 857, each found word for word in its Gutenberg text; first repeat in the Apr 22, 2029 pack (`simulate` now reports quote and word repeats too) |
| Words | 1,500 (target met) with original CC0 definitions; more than four years at Standard |
| History | All 366 days, 2,928 events |
| Site | Every push to `main` since Dec 19 deployed and passed (`deploy-site`); new content reaches packs from the Dec 27 draft (Thursday Dec 24) |
| Still open | X4 ratings to tune scoring, Phase 1’s two-week device exit |

## Art pool target reached (Dec 20)

The eleventh batch adds 258 National Gallery of Art works across 184 artist credits.
All six searches used the same base commit, `39f4728`. They returned 549 unique candidates.
After contact-sheet review and comparison with earlier prints, 144 wide and 114 portrait
images entered the pool. The other 291 IDs went into `skip.json`. The review corrected theme
tags on 62 works, including birds with “snow” in their names and riverside scenes tagged as
seascapes. Title and artist comparisons caught duplicate impressions that passed the hash
check, including *A Snow Slide in the City* and *The Apse of Notre-Dame*.

| Review run | Works kept |
| --- | ---: |
| [Winter](https://github.com/InvaderFry/frontispiece/actions/runs/50568021274) | 50 |
| [Sea](https://github.com/InvaderFry/frontispiece/actions/runs/50567999819) | 47 |
| [Architecture](https://github.com/InvaderFry/frontispiece/actions/runs/50568010949) | 44 |
| [Macabre](https://github.com/InvaderFry/frontispiece/actions/runs/50568016087) | 40 |
| [Woodcuts and engraving subjects](https://github.com/InvaderFry/frontispiece/actions/runs/50568005661) | 39 |
| [Sky and night](https://github.com/InvaderFry/frontispiece/actions/runs/50567993481) | 38 |

These counts group works by search. A work can carry several tags. The June 25, 2028
bird pack and July 23 woodcut pack now have 21 matching works each, up from 20 and 15.
The first repeat moved from July 23 to October 15, 2028. The import now trims stray line endings in NGA credit fields. The art build now stops before
any downloads. Further growth requires raising `art.pool_target` or making room in the pool.
Keep the records and cached images needed by published packs.

## Botanical plates and the National Gallery of Art (Dec 20)

The tenth batch adds 183 works. It includes 35 plates from Margaret Roscoe’s *Floral Illustrations of the
Seasons* (1831) and 73 from *The Botanical Magazine* (volumes 6, 7 and 9, 1793–95).
The magazine records credit William Curtis as publisher because the scans do not consistently
identify the illustrator. All 108 links were checked against the source bytes. The first
[National Gallery review](https://github.com/InvaderFry/frontispiece/actions/runs/50566272578)
yielded 34 selections from 60 rendered works, including garden views and flower studies.
The [bird review](https://github.com/InvaderFry/frontispiece/actions/runs/50566716461) added
41 more from 70 renderings, including Audubon prints. One work appeared in both searches.
Review rejected faint sketches, dark paintings and clipped blossoms.
The tag corrections include crane’s-bill flowers under birds and a sea-green background under sea.

With those additions, reserving every botanical plate until late in the cycle put 18 works
from one publisher in a single July 2028 pack. Selection now spreads large series across
packs. Within unseen theme matches, then within other unseen works, an artist with more
works left than packs gets priority. The reserve still breaks ties within each group.
The two-per-artist preference and the rules for repeats and holiday labels are unchanged.
The simulator reports any artist above that cap. All four December 2027 packs and the
three April 2028 spring holiday packs filled all 21 art slots with their theme. The June 25,
2028 birds pack has 20 bird works. The first repeat moved from April 30 to July 23, 2028.
A regression test covers a six-work series over three packs. The pool test checks the cache,
attribution fields, tags, flags and difference hashes across collections.

## Winter illustrations and review (Dec 20)

The ninth batch adds 31 US public-domain book illustrations from Project Gutenberg.
The source records include each book title, edition or approximate date, artist, book link
and a commit-pinned GITenberg scan. For *The Little People of the Snow*, the saved boxes
isolate the illustrations from the verse. The other books are *Winter Sports in Switzerland*,
*Thomas Nast’s Christmas Drawings for the Human Race* and *Holiday Tales: Christmas in the
Adirondacks*. Of 37 candidates, one hit the existing difference-hash cutoff. Contact sheets
excluded five more for seasonal mismatch, darkness or loss of detail. The nudity check now
distinguishes Christmas Eve from Eve. There are 143 winter works in the pool.

The Standard simulation starting Dec 27, 2026 kept all labels for 80 weeks. December 2027
went from 21, 21, 14, 6 to 21, 21, 21, 21 with the artist limit unchanged. The first repeat
was April 30, 2028. Holiday reuse now requires the actual date range and a reachable label.
A botanical rotation outside April 15–30 follows the normal no-repeat rule. Simulation restores
its original state paths and removes its temporary files even after an error.

### Next National Gallery of Art batch

The manual `review-nga` workflow downloads the two [NGA open-data tables](https://github.com/NationalGalleryOfArt/opendata/tree/main/data)
and returns contact sheets, an index, the base commit and a binary patch as the
`nga-review` artifact. It has read-only repository access. Review the sheets, check the base
commit and apply the patch with `git apply --check batch.patch` followed by
`git apply batch.patch` on the matching checkout. Finish steps 3–4 under Tools for adding art
before committing. The ordinary build does not fetch unreviewed NGA searches.

Locally, put `objects.csv` and `published_images.csv` in `out/nga` and run
`python -m tools.pool.build --nga out/nga --query "winter snow skating frost ice" --limit 36`.
Any whole title word matches. The catalog returned 110 prints, paintings and drawings with
primary open-access images before screening. The hosted workflow successfully retrieved
images even though the Cloud workspace blocks direct downloads from api.nga.gov.

New builds stop at the smaller of the remaining space under `art.pool_target` (2,000)
and the requested batch limit. Scores below `art.min_score` do not consume space.
Reaching the target never removes existing art or prevents a retag or rerender.

### Device scoring

Run `python -m tools.pool.scorecard > out/review.csv` for the latest published pack
or add `--pack YYYY-MM-DD`. Save each pack’s sheet separately. Match the slot and title
on the X4, enter `keep` or `drop` in rating and leave unseen cards blank. Note issues such
as lost detail, dark shadows, faint lines or poor framing. Judge the screen before looking
at the computed values. Run `python -m tools.pool.scorecard --summary out/review.csv`
with one or more sheets to compare mean metrics. Current weights remain 40% contrast,
30% tone balance and 30% fill pending device feedback.

## Quotes, fourth batch (Dec 20)

**Quotes 539 → 857**, so they last about as long as the art: at 7 a week the first repeat
is now the Apr 22, 2029 pack (it was about June 2028), six months after art's first repeat
(Oct 15, 2028). Most were taken straight from the source texts rather than recalled, which
avoids misquotation: a scratch script split public-domain Gutenberg books into sentences,
ranked the aphoristic ones, dropped any already in `data/quotes.json`, and the keepers were
picked by hand. Sources new to the set include La Rochefoucauld's maxims, Samuel Butler's
note-books, Goethe's maxims, Epictetus, Huxley, Schopenhauer, Coleridge's table talk,
Lubbock, Holmes, Jerome, Hazlitt, Shaw's maxims, Wilde's aphorisms, and nature and sea
writing for the theme packs (Beston's *The Outermost House*, Burroughs, Muir, Slocum, Dana,
Cherry-Garrard, Jefferies), plus Ruskin on architecture and Hearn, Okakura and Nitobe on
Japan. A smaller hand-written batch (novels, Tagore, and poems now in the public domain such
as Frost's *New Hampshire* and Stevens's *Harmonium*, both 1923) was checked the same way:
about half of the lines recalled from memory were already in, and a third failed the check
(misquotations such as the "candle or the mirror" line, or a speech tag splitting the line in
the book); a few were replaced with the wording printed in the edition. Poem lines keep their
line breaks. `verify-quotes`: 857 of 857 match; every quote fits its card (tests).
New theme tags: sea 47 → 80, botanical 46 → 66, winter 39 → 55, astronomy 29 → 42, birds 25 → 34,
maps 25 → 27, macabre 24 → 26, architecture 12 → 17, japanese-prints 11 → 16.

`python -m tools.simulate` now also prints the first quote and word repeat.

## Cloudflare clock (`worker/`)

### Paused (Dec 23, 2026)

The owner removed both cron triggers to free slots under Cloudflare's free limit of 5 per
account, and to see how well GitHub's own schedules do alone. The Worker, its token and its
status page are still deployed; nothing calls `scheduled()`. The rest of this section
describes the clock as it works when the triggers are on.

- **What to watch:** `draft-pack` Thursday 5:37 pm (backup Friday 9:17 am) and `publish-pack`
  Saturday 5:37 pm (backup Sunday 9:17 am), Central. Before the pause, GitHub started the
  Dec 19 evening publish at 8:16 pm and the Dec 20 morning one at 1:19 pm.
- **If a run is missed:** Actions tab → `publish-pack` → Run workflow (`draft-pack` first if
  there is no draft).
- **Status page:** it will answer 503 with `"dispatch_overdue": true` once the last dispatch
  is more than 9 days old. That is expected while paused; `overdue` still tells whether the
  pack itself is late.
- **To resume:** restore the `crons` line in `worker/wrangler.toml` and run
  `npx wrangler deploy` from `worker/`. The evening trigger alone is enough (one slot).

### How it works

A Worker with Cron Triggers starts `draft-pack` and `publish-pack` through GitHub's
`workflow_dispatch` API at the same Chicago times as the GitHub schedules (Thursday and
Saturday 5:37 pm, Friday and Sunday 9:17 am). Cron Triggers run in UTC, so each slot is
listed at both Central offsets and the Worker dispatches only when the Chicago clock
matches; daylight saving needs no edits. GitHub's schedules stay as the backup, and a double
start does nothing (the second run finds the draft made or the pack published).

Opening the Worker's URL shows the live pack from `status.json`, whether GitHub accepts
the token (`"token": "ok"`), and the last accepted dispatch (`last_dispatch`, the proof that
the token can start runs). It answers 503 when the last publish or the last dispatch is more
than 9 days old, or the token doesn't work. The GitHub check is cached for 10 minutes, so
page visits don't spend the scheduler's API quota. The Worker trims stray whitespace from the token.

Tests: `node --test worker/index.test.mjs`.

### Setup

*Deployed Dec 19* to the owner's Cloudflare account as `frontispiece-clock`, with both cron
triggers: <https://frontispiece-clock.zachary-derrick.workers.dev/> shows the live pack.
Redeploy after editing `worker/index.js` with `npx wrangler deploy` from `worker/`.

Still to do (owner), the GitHub token, which is stored on the Worker, not in the repo:

1. GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens →
   Generate new token. Repository access: **Only select repositories →
   InvaderFry/frontispiece**. Permissions: **Actions: Read and write**. Note the expiry
   date and renew it before then.
2. Cloudflare dashboard → Workers & Pages → **frontispiece-clock** → Settings → Variables
   and Secrets → Add. Type **Secret**, name `GITHUB_TOKEN`, value: the token. Deploy.
3. Check: open the Worker's URL and look for `"token": "ok"`. After the next Thursday
   5:37 pm Central, the Actions tab shows a `draft-pack` run started by `workflow_dispatch`.

Dec 19: working. The first token got a 401; after the owner replaced it, the status page shows
`"token": "ok"` and a test dispatch through the Worker's own code started `draft-pack`
(run 50435082906), which reconciled and skipped as expected. Renew the token before it expires;
the status page turns 503 when it stops working.

## Content added

Packs are **Standard (42 cards)** from the Dec 27 pack on (set Dec 19); the Dec 20 pack stays
Light. At 21 art cards a week the unseen art (1,528 works) lasts about
72 packs (art first repeats in the May 14, 2028 pack); quotes (539, 7 a week) last
about 77 packs (into June 2028) and words (1,500, 6 a week) about 250 packs (into 2031)
before they repeat, least recently used first.

| Content | Phase 1 | Dec 19 |
| --- | --- | --- |
| Art | 72 works | 226 works, then 540 (second batch), then 641 (maps), then 803 (third batch), then 897 (winter and botanical), then 1,176 (fourth batch), then 1,350 (fifth batch), then 1,433 (sixth batch), then 1,471 (seventh batch), then 1,528 (eighth batch) |
| History | Dec 19 – Mar 4 | All 366 days, 2,928 events (8 a day) |
| Quotes | 43 | 216, then 394, then 539, then 857 (Dec 20) |
| Words | 42 | 206, then 456, then 907, then 1,500 |

**Art.** 75 new searches in `pool/queries.json` (maps, woodcuts, birds, sea, night skies,
architecture, and artists beyond Dürer and Hiroshige: Callot, Hollar, Goya, Doré, Daumier,
Vallotton, Winslow Homer, Kuniyoshi, Kunisada). Of 196 works fetched, 15 were objects
(vessels, coins, a clock, sculpture) and 27 looked bad on e-ink after a contact-sheet review
(very dark paintings, near-blank sketches, framed photos, thin strips); those are in
`pool/skip.json`. The Art Institute's search returns every kind of object, so `build.py`
now keeps only flat works there (prints, drawings, paintings) by classification.

**Quotes.** 173 new, all public domain (authors from Plato to Thoreau, Emerson, Dickinson,
Austen, Twain, Wilde). Each was checked word for word against a Project Gutenberg text
(`python -m tools.import_text verify-quotes`: 216 of 216 match), with the book's Gutenberg
number and link on the record. Lines quoted by others, such as Johnson's via Boswell, are
credited to the book they appear in. Each fits its card at 220 characters or less.

**Words.** 164 new everyday words with original CC0 definitions, examples and short
etymologies; every one fits its card with and without the etymology line.

**Credits.** `python -m tools.credits` writes `CREDITS.md` from the records (every work
with its museum link, every quote with its Gutenberg book, the CC0 words, Wikipedia history
under CC BY-SA 4.0, the OFL fonts). `build-pool` and `import-history` rewrite it when they
commit; run it by hand after editing quotes or words (`--check` reports a stale file).

Themes after the first batch: japanese-prints 46, architecture 39, sea 37, astronomy 30, botanical 27,
woodcuts 25, winter 23, birds 20, macabre 18, maps 10 (several are 1909 Plan of Chicago
plates). At Standard, the first maps pack (Mar 7) had only 4 maps among its 21 works.

**Art, second batch (Dec 19).** 97 new searches (maps, plans and city views, birds by
species, Bewick, Japanese bird-and-flower prints, and landscape etchers: Haden, Daubigny,
Zorn, Jongkind, Millet, Lepère, Ruisdael, Waterloo, Everdingen, Claude). 370 works came in;
a contact-sheet review dropped 56 (very dark paintings, near-blank sketches, small images
on wide margins, thin pillar prints, book covers, a newspaper page, and two works already
in the pool from the other museum that the hash missed), leaving **540**. Theme tagging:
`maps` also matches pianta, carte, kaart, karte and bird's-eye view; `birds` names more
species; and both now match only the title, medium and museum keywords, not the long
description, which mentions a crane on a building site or a dove in an Annunciation.
`python -m tools.pool.build --retag` reapplies the tags (10 older works changed).
Themes now: japanese-prints 119, architecture 68, sea 64, birds 62, astronomy 55,
woodcuts 44, botanical 42, macabre 40, winter 33, maps 14. A simulated year at Standard from
the Dec 27 pack labels every themed pack (maps 9 of 21 on Mar 7 and 6 of 21 on Oct 17)
except the second and third winter packs of Dec 2027. Maps stayed the thinnest theme: the Art Institute and Cleveland hold few.

**Maps from the Library of Congress (Dec 19).** A new source, `loc` in
`tools/pool/sources.py` and `art.sources`, searches the Geography and Map Division. Its
digitized maps are free to use unless a Rights Advisory says otherwise, so a map is kept
only with no rights or access advisory, a date of 1930 or earlier (US public domain), and a
single image (multi-sheet sets are left out). Each kept map is looked up for its credits
(mapmaker, date, medium); images come from the IIIF service at the same 1,686 px width as
the Art Institute's. loc.gov answers bursts with 503s, so calls are 1.5 s apart and retried;
the 30 searches in `pool/queries.json` (bird's-eye views, city plans, world maps, harbour
and coast charts, portolans, pictorial maps, regions) took about 40 minutes, and later builds
don't look up maps already in the pool or skipped. 127 came in; review dropped 26 (dark or
faded scans, manuscript fragments, globe photographs and gores, brochure pages, a text
broadside), leaving **641 works, 115 tagged maps**. Captions read "Library of Congress";
cataloguers' bracketed titles lose their brackets. LoC subject headings say "Earth
(Planet)", which no longer counts as astronomy. The simulated year now fills both maps
packs (Mar 7, Oct 17) with 21 maps of 21; art first repeats in the Jul 18, 2027 pack.

**History.** Importing through this session's proxy runs at about one day a minute
(Wikimedia rate limits), so the rest goes through a new manual workflow:
Actions → **import-history** → Run (defaults: all 366 days, keeping days already saved).
`import_text check` validates every history day (ids, filing, month and day, kind, year,
categories, attribution); `check --complete` also requires all 366 days (the tests run it).
Wikipedia gives BCE years as negative numbers (35 events before 500 AD, 7 BCE); cards print
them as "3102 BC" (renderer 1.1).
GitHub's runners are rate-limited too: the first run went past 55 minutes. The workflow
now stops the import at 90 minutes and commits the days it saved, so run it again until
every day is in (`import_text check` prints the count). The second run finished all 366.

`build-pool` and `import-history` now use their own concurrency group
(`frontispiece-content`): GitHub keeps only one *pending* run per group, so a long download
holding the publishing lock could have had a queued `publish-pack` cancelled. They only commit
`pool/` or `data/` and rebase onto `main`, so they can't race a state commit. Every workflow
checks out the newest `main` when it starts, so a run that waited for the lock sees what the
run before it committed.

## Review response (Dec 19)

An outside review of `042035b` raised these; all were checked against the code.

| Finding | Done |
| --- | --- |
| H1 Rolling back from 42 to 28 cards leaves `fp-029`–`fp-042` in the rotation | A previous pack with fewer cards than the current one isn't offered as a rollback (so the Dec 20 pack isn't, during the Dec 27 week). A current pack smaller than the one before says in its description which files to delete on a computer. Automatic cleanup stays in Phase 3. Changed Dec 27 at the owner's request: smaller earlier packs are listed, with the leftover files named |
| H2 A failed verification rebuilds the old site from today's code, which can refuse | `publish-pack` downloads the exact live site (the newest `github-pages` artifact from a successful run, kept 90 days now, not 1) before deploying, and redeploys those bytes if verification fails. Rebuilding is only a fallback. The download was tested against the live site; the failure path itself hasn't run |
| H3 A lost revision commit blocks publishing for good | Reconcile repairs it: if the live pack is the recorded one plus one revision and every live card matches the live manifest's sha256, the record moves to the live revision (theme and history kept). Otherwise it stops, as before |
| M1 Themed packs with none of their theme | Ordinary packs keep unseen works tagged with any theme due in the next 8 packs in reserve; a themed pack reuses its theme's works first once they are 6 weeks old; and a pack is labelled with its theme only if at least a quarter of its art has it (`theme_dropped` records the rest). Simulated year at Standard: architecture and sea packs went from 5–6 to 21 of 21 |
| M2 Reconcile ignored checksums | It compares each card's sha256 when the record has one and stops on a difference |
| M3 Import failures reported as success | Exit 124 (the 90-minute stop) is a warning; any other failure commits the saved days, then fails the run |
| M4 Queued runs saw stale commits; long jobs held the lock | Checkout of `main`; content jobs in their own group (above) |
| M5 A failed draft preview deploy wasn't retried | `status.json` carries the draft's identity; the Friday backup (`publish preview`) deploys the preview when the live one is missing or stale |
| M6 History validation gaps | Above |

Agreed but left for later, with reasons:

- **Quotes and words** reach SPEC's targets (500+ and 1,500) in later batches; at 216 and
  206 they cover about seven months at Standard.
- **dHash, not pHash.** The `phash` field holds a 64-bit difference hash. It has caught the
  duplicates seen so far; renaming 226 records isn't worth it until the hash changes.
- **Scoring** is contrast, tone balance and fill. Contact-sheet review stays until a better
  score is checked against those reviews.
- **`art.pool_target`** isn't used by the build yet; it will drive automatic growth.
- **`quotes.modern_ratio`** above 0 only allows modern quotes, it doesn't hold the ratio
  (there are none yet). Phase 4.
- **Gallery** previews are re-rendered on every build (about 2,200 a year at Standard).
  Fine for now; storing them at publish time is the fix when builds get slow.

## Second review response (Dec 19)

A follow-up review of `a50ed16` found these; each was reproduced in a test before fixing.

| Finding | Done |
| --- | --- |
| H1 The rollback copy is picked by run conclusion, so after a lost state commit it can be an older revision than the live one | `save-live-site.sh` now takes artifacts from any run (newest first, up to 10) and keeps the first whose `status.json`, `catalog.json` and current pack manifest are byte-identical to the live ones (`python -m tools.publish matches-live`). `status.json` carries the build time, so only the deployed build matches |
| H2 Revision repair accepted a manifest missing a card; the unrecorded-pack repair checked no files | One validator (`manifest_problems`) for both repair paths: declared count equals the cards listed, slots are `fp-001`…`fp-NNN` once and in order, the catalog lists the same files, a revision has as many cards as its record, and every live card matches its sha256 |
| M1 The draft marker hashed only the cards | It hashes the whole draft record plus the renderer version, so a render-setting or renderer change shows as a new preview. (The first Friday after this lands, the backup redeploys the preview once, since the marker format changed) |
| M2 Vetoes could leave a theme label with none of the theme | `apply_vetoes` rechecks the label after replacements (and may restore one dropped at drafting); replacement art prefers the drafted theme and keeps upcoming themes' works in reserve, as selection does |
| M3 Every status-page hit spent a GitHub API call; a read token doesn't prove dispatch works | The Worker caches its GitHub check for 10 minutes per instance and shows `last_dispatch` (the newest `workflow_dispatch` run: workflow, time, conclusion). The page answers 503 when no dispatch was accepted in 9 days, as well as for a bad token or an overdue pack. Manual "Run workflow" clicks count as dispatches too |
| L1 A quarter rounded down (5 of 21) | `max(3, ceil(n / 4))`: 6 of 21 at Standard |

## Text, second batch (Dec 19)

**Quotes 216 → 394.** 233 candidates from public-domain books (Thoreau, Emerson, Whitman,
the Romantics, Austen, the Brontës, Dickens, Twain, Conrad, Doyle, Stevenson, Kipling,
Tagore, Fitzgerald's *Gatsby* (1925), Joyce's *Dubliners*, Bierce's *Devil's Dictionary*,
and more), each checked word for word against the Gutenberg edition named on the record.
68 failed the first check: wrong edition or book ID, a translation worded differently, or
a line that is a popular misquotation (the "mountains are calling" line isn't in Muir's
book; the "no bad weather" line isn't Ruskin's). For 13 the real passage was found in the
text and used as printed there (Thoreau's "The mass of men lead lives of quiet
desperation", Austen's "My idea of good company, Mr Elliot, …"); the rest were dropped.
Five were already in. `verify-quotes`: 394 of 394 match.

**Words 206 → 456.** 250 new everyday words with original CC0 definitions and examples, 222
with a short etymology, tagged for themes where they fit (architecture, sea, winter, birds,
maps and astronomy most). Every one fits its card with and without the etymology line.

**Sample review (Dec 19).** A random 45 of the new words and 30 of the new quotes were read
against the records. Definitions, pronunciations, examples and etymologies held up; quote
attributions and years match their books (plays dated by first printing, Chaucer by
approximate date). One fix came out of it: the new quotes' `shortened` flag had been set
from closing punctuation alone, so lines lifted from longer sentences (most poem lines,
Thoreau's "We need the tonic of wildness") read as whole. It is now worked out from each
quote's boundaries in its Gutenberg text (80 corrected). The flag isn't shown on cards or
pages yet; it records whether the quote is an excerpt.

## Text, third batch (Dec 19)

**Quotes 394 → 539.** 168 candidates: more Thoreau, Emerson (*Nature*, the essays), Melville,
Dickens, Austen, Twain's calendar maxims, Bierce's *Devil's Dictionary* (including Ocean,
Telescope and Architect for the theme packs), Shakespeare's plays and sonnets, Bacon, Pascal,
Johnson through Boswell, Gibran, Tagore, Blake, Burns and others. Each was checked word for
word against the Gutenberg text on its record, de-duplicated against the existing quotes
(either one inside the other counts), and rendered to make sure it fits. 26 failed the first
pass: three were reworded to the edition's text (Sonnet 73's "ruined choirs", Cymbeline's
"o' th' sun", Van Helsing's "lights; you are one"), two were dropped because a speech tag
splits the line in the book (the Duchess's "If everybody minded their own business", Humpty
Dumpty's "When I use a word"), and the rest weren't in the named book (Westminster Bridge,
Crossing the Bar and others in selections that leave them out; misattributions such as
"Familiarity breeds contempt") or were already in. The excerpt flag (`shortened`) comes
from each quote's boundaries in its source, as in the second batch. `verify-quotes`: 539
of 539 match.

**Words 456 → 907 → 1,500.** 451 new words with original CC0 definitions, examples and short
etymologies, in four batches: printmaking and Japanese art (aquatint,
baren, bokashi, mezzotint, surimono, tokonoma), the macabre (catacomb, ossuary, memento mori,
revenant), the garden (calyx, coppice, espalier, rhizome), the sea and ships (binnacle,
gunwale, portolan, spinnaker), the sky (asterism, gibbous, occultation, parallax), birds
(covey, eyrie, nuthatch, osprey), maps (cartouche, graticule, hachure, toponym), winter
(firn, graupel, sastrugi) and buildings (clerestory, loggia, mullion, quoin), plus about 230
everyday good words. Theme tags are given only where the word itself belongs to the theme,
not where only its origin or example does (a goose in the example doesn't make a word
`birds`). Woodcuts went from 5 tagged words to 21 and Japanese prints from 4 to 20, so their
theme packs can carry a matching word. Every word fits its card with and without the
etymology line; ids are unique.
A second round of five batches the same day added 593 more, mostly everyday good words with
more of the land and shore (causeway, escarpment, marram, tarn, whitecap), winter (boreal,
inglenook, mistletoe, snowdrop) and the workshop (chapbook, colophon, lithograph, wainwright).
Each batch was read through before it went in: near-duplicates of words already there were
dropped (ebullience next to ebullient, tranquility next to tranquil, engraver next to
engrave), as were a few too rare to be good company (aurulent, dulcitude) and coinages
(fjordland). **1,500 words**, SPEC's target.

**Pool build: a refused search is skipped (Dec 19).** loc.gov answered a burst with a 429
partway through the third art batch's searches, and the exception ended the whole run after
every museum search had been made, so nothing was kept. `build.py` now logs a failed search
("failed (…); skipped this time") and carries on with the rest, as SPEC's failure table
expects of a museum that's down; the next run tries that search again. Tested with a fake
source that refuses one search.

## Art, third batch (Dec 19)

105 new searches aimed at the thinner themes and the printmakers not yet in: winter
(skating, sleighs, snowstorms, frost, Christmas), the macabre (Redon, Klinger, Ensor, Rops,
Bresdin, vanitas, the dance of death, Piranesi's *Prisons*), botanical plates (Besler,
Merian, Ehret, Redouté, Thornton's *Temple of Flora*, herbals), the sky (Beham's and
Aldegrever's planets, the Tarocchi spheres, zodiacs), the sea (shipwrecks, storms, fishing
boats), Japanese printmakers (Utamaro, Harunobu, Hiroshige's Edo, Hokusai's Fuji) and
Henri Rivière, Gauguin's woodcuts, Venice. 257 works came in. The broader Art Institute
searches pulled in many oil paintings, and the contact-sheet review dropped 95: dark
paintings (most of them), small images on wide margins, pillar prints, near-blank sketches
(Whistler's sparser Venice plates), a book cover, a newspaper page, a sheet-music cover,
photographs, the Art Institute's copies of three Homer wood engravings that Cleveland also
has, a second impression of Meryon's *Mortuary*, three Chinese prints that the
`japanese-prints` pattern ("woodblock print") would have mislabelled, and works whose theme
tag was wrong (Degas's ballet *Star* as astronomy). **803 works** now. Themes: japanese-prints
148, maps 115, architecture 91, sea 90, astronomy 78, botanical 74, macabre 70, birds 64,
woodcuts 57, winter 52.

The `astronomy` pattern matched "night" inside "knights" and the Art Institute's "night
scenes" and "nightlife" keywords on café paintings; it now needs "night" as a word and not
followed by those. `--retag` changed two older works (Dürer's *Knight, Death, and the
Devil* and the Maximilian arch), both rightly.

A simulated year at Standard from the Dec 27 pack labels every themed pack (botanical 18 of
21 in August, the rest 21 of 21) except, as before, the third and fourth winter packs of
December 2027 (four winter packs in one month); art first repeats in the Sep 12, 2027 pack.

## Winter and spring (Dec 19)

The last simulation left two December 2027 winter packs unlabelled, and SPEC's spring
botanical holiday wasn't in `config.json`. Changes:

- **Spring holiday.** `config.json` (and SPEC's example) now has `botanical` from Apr 15 to
  Apr 30, before macabre and winter. The Dec 27 pack isn't affected (holidays are matched by a
  pack's start date).
- **More winter and botanical art.** Higher limits and new searches in `pool/queries.json`
  (snow and winter prints from Hiroshige, Hasui, Harunobu, the Dutch winter landscapes, Homer's
  sleighing engravings; Redouté, Fletcher's *Twelve Months of Flowers*, Holsteyn's tulips,
  irises, peonies, chrysanthemums). 152 works came in; the review dropped 58: dark oils (Monet's
  wheat stacks, Renoir, Brueghel's bouquet), images too small for their margins, a Stieglitz
  photograph, newspaper pages (Daumier, Harper's), Chinese prints the `japanese-prints` pattern
  would mislabel, and works whose theme tags were wrong (portraits and battle scenes tagged
  botanical, Thornton plates tagged architecture or macabre, actor prints tagged botanical by
  their play's title, a Bellows self-portrait tagged winter). **897 works**: japanese-prints 173,
  botanical 120, maps 115, architecture 93, sea 91, astronomy 80, winter 77, macabre 70, birds
  68, woodcuts 59.
- **Reserve after the pool cycles.** Ordinary packs kept an upcoming theme's works in reserve
  only while they were unseen; once every work had been used, the October and November packs
  took winter works back. The reserve now also applies to reused works (`art_candidates`).
- **Artist cap vs. theme.** Winter art is concentrated (Hiroshige 12, Homer 12), and the cap of
  two works per artist made the fourth December pack fill with general art (5 of 21). A themed
  pack now first takes its label quota (a quarter of its art) from its theme, under the cap if
  it can and over it if it must (`themed_quota`). It still never takes a used work over an unseen
  one, and only reuses theme works at least 6 weeks old. Packs before October 2027 come out
  exactly as before (checked by simulation with the old and new code); tests cover both changes.

A simulated 60 weeks at Standard from the Dec 27 pack labels every themed pack: the Apr 18 and
Apr 25 botanical packs 21 of 21, botanical in August 21 of 21, the December 2027 winter packs
21, 21, 19 and 6 of 21. Art first repeats in the Oct 17, 2027 pack.

## Art, fourth batch (Dec 19)

147 new searches for printmakers not yet in the pool (Stefano della Bella, Hollar's
seasons, Israël Silvestre, Reinier Nooms, Paulus Potter, Karel Dujardin, Hans Sebald Beham,
Altdorfer, Cranach, Jacque, Lalanne, Appian, Legros, Pennell, Muirhead Bone, Frank Short,
Ernest Haskell, Edward Calvert, Blake's Virgil, David Lucas after Constable, Henri Rivière,
Steinlen, Kiyonaga, Shunshō, Koryūsai, Hokkei, Kōno Bairei, Gekkō, Toshikata, Kyōsai), for
animals, volcanoes, seasons and months, Egypt and Rome, and for 18 more kinds of Library of
Congress map (panoramic city views, Yellowstone, national and city maps). 413 works came in;
the contact-sheet review dropped 129: dark and murky prints (mezzotints most of all), images
small on wide margins, near-blank sketches and faint washes, pillar prints and sheets holding
several prints (a pentaptych, a frieze, Calvert's grid), posters, covers and broadsides that
are mostly lettering (Posada's *Calavera*, Steinlen's *Le Coupable*), a photograph, second
impressions, jigsaw-puzzle maps with their boxes, dense railroad and county maps, a fifth map
of China, and nudes the `nudity` pattern misses (Beham's Hercules series, Mantegna's
bacchanals, Cassatt's bathing child). Five older works went for the same clear reasons (two
near copies, a counterproof, a photograph, an unflagged nude); other older works were left as
earlier reviews decided. **1,176 works**.

**Theme tags corrected per work.** Cleveland's descriptions mention things in passing ("death"
in a Psyche story, "night" in a theatre print, "sea" behind a courtesan), and its Suzhou prints
match `japanese-prints` by medium. Earlier batches dropped such works; this one keeps them and
lists the wrong themes in `pool/skip.json` under `wrong_themes` (133 works, older ones
included), which the build and `--retag` leave off. Themes now: japanese-prints 208, maps 148,
architecture 117, botanical 116, sea 91, winter 75, woodcuts 74, astronomy 73, birds 65,
macabre 53.

**Holiday works in reserve all year.** A larger pool first repeats art later (Jan 16, 2028),
so the themed packs late in 2027 could no longer fall back on reusing their theme's works: in
a simulated 60 weeks the second macabre pack and three December winter packs lost their labels
(ordinary packs had used those works months earlier, before the 8-pack horizon reached them).
Ordinary packs now leave the unseen works of every holiday theme for last all year
(`reserved_themes`), and the horizon for rotation themes is 12 packs. The no-repeat rule is
unchanged. Simulated 60 weeks at Standard from the Dec 27 pack: every themed pack labelled,
both macabre packs 21 of 21, the December 2027 winter packs 21, 7, 6 and 6 of 21, the Jan 9,
2028 astronomy pack 6 of 21; art first repeats in the Jan 16, 2028 pack.

**Third review (Dec 19).** Two findings on the pool build, both accepted: the per-search handler
caught every exception, so a malformed query (no `limit`) ended in a clean build that added
nothing; and a failed Met lookup still aborted the whole run. Only network failures
(`sources.NETWORK_ERRORS`: `OSError`, which covers HTTP errors and timeouts, and
`http.client.HTTPException`) now skip a search or a Met object; anything else stops the build.
Tests cover a query without its limit and a Met 429 after other works were found. The per-image handler is
narrowed the same way: a refused download or a file Pillow can't read skips one work, but an
error while framing or dithering stops the build rather than skipping every work.

## Art, fifth batch (Dec 19)

195 new searches, mostly for the thinnest themes: birds (crows, ravens, magpies, kingfishers,
storks, falcons, Audubon, Bewick), the macabre (dances of death, memento mori, Baldung, Urs Graf,
tombs, the Apocalypse, the Last Judgment), the sky (constellations, Saturn, moonlight, night
scenes), woodcuts (chiaroscuro, Ugo da Carpi, the *Nuremberg Chronicle*, Vallotton, Munch,
Feininger), winter and the sea; printmakers not yet in (Frank Benson, John Taylor Arms, Childe
Hassam, Martin Lewis, Thomas Moran, McBey, Brangwyn, Bracquemond, Kunichika, Hiroshige's
*Kisokaidō*, Hiroshi Yoshida); and 20 Library of Congress map searches (star charts, European
countries, American cities, Hawaii, the West Indies). Only works the museums mark public domain
or CC0 come in, as before. 353 works came in; the contact-sheet review dropped 177: images small
on wide margins (the most common reason), faint washes and sketches, dark paintings and
mezzotints, photographs, unflagged nudes (Beham's *Hercules* again, Baldung's *Death and the
Maiden*, Munch), pages of text from the *Nuremberg Chronicle*, posters and covers that are
mostly lettering, sheets holding several images, color bars left at a scan's edge, a lynching
and a child under a car (Bellows, Vallotton), and from the Library of Congress county,
railroad and fire-insurance maps, dark or faint scans and multi-sheet sets. Two more were
second copies of works already in the pool (Baldung's *Bewitched Groom*, Dürer's southern star
chart), and four duplicated another new work (a second Tarocchi *Saturn*, Legros's *Pigeon
Tower*, Hiroshige's *Nagakubo*, a *Sibyl* from both museums). 22 works keep their place with wrong theme tags listed in
`wrong_themes` (Holbein's *Dance of Death* plates as architecture, Suzhou prints as
japanese-prints, "star" redoubts and kabuki "stars" as astronomy). No older work changed.
**1,350 works**: japanese-prints 236, maps 173, architecture 128, botanical 122, sea 111,
woodcuts 107, birds 84, astronomy 80, winter 79, macabre 72.

The Art Institute refused 32 image downloads with a 403 during the run; the build skips those
works and tries them again next time.

A simulated 60 weeks at Standard from the Dec 27 pack labels every themed pack: both macabre
packs 21 of 21, the December 2027 winter packs 21, 12, 6 and 6 of 21 (was 21, 7, 6, 6), the
Jan 9, 2028 astronomy pack 20 of 21 (was 6). Art first repeats in the Mar 12, 2028 pack.

**Fourth review (Dec 19).** Four findings, all accepted, each with a regression test:

- *A small custom mix overflowed* (P1). A themed pack's label quota is at least three works,
  so a custom mix of 0–2 art cards left a negative remainder and `pick_art` took the whole pool
  (the 63-card limit stopped it at publish). The quota is now capped at the pack's art count, and
  `pick_art` returns nothing for `n <= 0`.
- *The quota could add avoidable repeats* (P2). Once fewer unseen works remained than a pack
  needs, `themed_quota` offered every theme work used 6+ weeks ago; a 21-work pack with 20 unseen
  could take 6 repeats. It now offers only as many used works as the pack is short of unseen
  ones, so the no-repeat rule holds exactly (the label may go instead).
- *Veto replacements ignored the quota* (P2). A replacement now takes a theme work first, over
  the artist cap if it must, when the pack would otherwise fall below its label quota, as
  `select` does.
- *Local errors were swallowed in the pool build* (P3). The per-work handler caught every
  `OSError`, so a broken cache folder or a full disk ended in a clean build that added nothing.
  Only a failed download or an image that won't decode now skips a work (`build.Skip`); cache,
  disk and rendering errors stop the build.

The simulated 80 weeks at Standard from the Dec 27 pack come out as before.

## Art, sixth batch (Dec 19)

147 new searches, weighted toward winter (the last December 2027 packs had 6 winter works of
21): snow and ice prints from Hasui, Koitsu, Kasamatsu, Twachtman and Hassam, skating, sledding,
snowballs, the four seasons and the months; then the macabre (Goya's *Disasters of War* and
*Disparates*, ghosts, witches, cemeteries), the sky (moonrise, crescent moons, Yoshitoshi's
*One Hundred Aspects of the Moon*, astronomers), birds (Audubon, Koson, cranes, ducks, owls),
printmakers not yet in (Chahine, Guérard, Marius Bauer) and 10 Library of Congress maps.
175 works came in; the review dropped 92: small images on wide margins again the most common
(most of Goya's *Disasters* are small plates on large sheets), dark paintings, sketches, a
photograph, thin strips (a *Last Supper* pair), sheets of several images, unflagged nudes, a
second impression of Dürer's *Virgin with a Starry Crown* and of Bracquemond's *Swallows*, and
small or faint maps and a fire-insurance plan. 11 works keep their place with wrong theme tags
in `wrong_themes`. No older work changed. **1,433 works**: japanese-prints 258, maps 181,
architecture 131, botanical 126, sea 113, woodcuts 110, birds 99, astronomy 93, winter 93,
macabre 78. The Art Institute refused 38 downloads with a 403; they're tried again next time.

A simulated 80 weeks at Standard from the Dec 27 pack labels every themed pack; the December
2027 winter packs come out 21, 20, 6 and 6 of 21 (were 21, 12, 6, 6) and the Jan 9, 2028
astronomy pack 21 of 21. Art first repeats in the Apr 9, 2028 pack. Filling the last two
December packs would take about 30 more winter works.

## Art, seventh batch (Dec 19)

82 searches for winter and the macabre only: snow at temples, shrines, bridges and villages,
falling snow, snow at night, New Year prints, Dutch winter scenes, Kiyochika, Yoshitoshi and
Koson in snow, Holbein's *Dance of Death*, Rethel, ghosts and nightmares. 71 works came in; the
review dropped 33 (small images on wide margins, dark paintings, a textile, a five-panel print,
a nearly black moon, a nude painting, a second impression of Hiroshige's *Gion Shrine in Snow*)
and lists 3 works' wrong theme tags. **1,471 works**; winter 109 (was 93), macabre 86 (was 78).

A simulated 80 weeks at Standard from the Dec 27 pack: the December 2027 winter packs come out
21, 21, 11 and 6 of 21 (were 21, 20, 6, 6); every pack in the first 60 weeks keeps its label.
The Apr 16, 2028 botanical pack, one week before art first repeats (Apr 23, 2028), comes out 5 of
21 and loses its label: its unseen botanical works are gone, and since the fourth review the
quota no longer adds a repeat while unseen works remain. More art pushes that week later.

## Art, eighth batch (Dec 20)

99 searches: more winter and snow prints (Harunobu, Koryūsai, Utamaro, Toyokuni, Hiroshige,
Hokusai), flowers for the spring botanical packs (cherry and plum blossom, camellias, lotus,
wisteria, morning glories, orchids, poppies), and Netherlandish and Italian engravers not yet in
(Bosse, de Hooghe, Luyken, de Passe, Collaert, Galle, Sadeler, Merian, Cort, Raimondi). 124 works
came in; the review dropped 67 (small plates on wide margins, most of the engravers' series;
dark paintings; unflagged nudes; color bars at a scan's edge; a pillar print; album covers; a
second impression of *A Winter Morning on the Quai de l'Hôtel de Ville*) and lists 4 works'
wrong theme tags (Suzhou prints as japanese-prints). **1,528 works**; botanical 139 (was 126),
winter 112.

A simulated 80 weeks at Standard from the Dec 27 pack: the December 2027 winter packs come out
21, 21, 14 and 6 of 21 (were 21, 21, 11, 6); art first repeats in the May 14, 2028 pack. The
spring 2028 botanical packs come out 21, 18, 6 and 0 of 21: the Apr 30, 2028 pack loses its
label. As with the Apr 16 pack after the seventh batch, the unseen theme works are gone in the
weeks just before the first repeat, and the quota no longer reuses a work while unseen works
remain (fourth review). Whether a holiday pack may reuse old theme works there to keep its
label is the owner's call; more art moves the week later either way.

## Holiday packs keep their label (Dec 20)

After the eighth batch the Apr 30, 2028 spring botanical pack, two weeks before art first
repeats, came out 0 of 21 and unlabelled: since the fourth review the quota reuses a work only
when the pack is short of unseen works overall, and every unseen botanical work was gone. The
owner left the choice to Claude, who chose to keep holiday labels: a holiday pack (winter,
macabre, spring botanical; `is_holiday`) may now reuse theme works at least 6 weeks old, but only
as many as it needs to reach its label quota (`themed_quota(..., holiday=True)`). Rotation themes
keep the strict rule. Simulated 80 weeks at Standard from the Dec 27 pack: every themed pack
labelled; Apr 30, 2028 botanical 6 of 21 with six reused works, so the first repeat moves from
May 14 to that pack; nothing else changes. Test: `test_a_holiday_pack_reuses_old_theme_works_for_its_label`.

## Tools for adding art (Dec 20)

The steps every batch above followed, now in the repository:

1. Add searches to `pool/queries.json` (a search's results don't change, so a batch needs new
   ones; duplicates add nothing). Only public-domain or CC0 works come in.
2. `python -m tools.pool.build --cache <dir>`: about an hour, most of it the Library of Congress
   searches (1.5 s apart). Art Institute image downloads sometimes answer 403; those works are
   skipped and tried again next time.
3. `python -m tools.pool.contact_sheet <dir>` makes sheets of the works not in `HEAD`. Drop works
   that look bad on e-ink (small images on wide margins, dark paintings and mezzotints, faint
   sketches, photographs, nudes the `nudity` pattern misses, text pages, posters, strips and
   sheets of several prints, county or railroad maps, second impressions) into `pool/skip.json`
   `ids`, remove them from `pool/art.json` and `pool/art/`, list wrong theme tags under
   `wrong_themes`, then `python -m tools.pool.build --retag`. Check new works' `phash` against the
   pool for copies from the other museum.
4. `python -m tools.credits`, `python -m pytest -q`, and `python -m tools.simulate --weeks 80`
   (drafts a pack a week against a temporary copy of `state/`; prints each themed pack's label
   and the first repeat). Commit the batch in one commit with the review notes here.

Keep a batch's new searches uncommitted until its review is done: `build-pool` on `main`
would add the works unreviewed.
