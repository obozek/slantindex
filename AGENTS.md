# Working on SlantIndex

SlantIndex measures airtime on ČRo Plus. Read [DESIGN.md](DESIGN.md) for the release scope, [METHODOLOGY.md](METHODOLOGY.md) for the counting rules, [SOURCES.md](SOURCES.md) for the evidence required to match broadcasts and participants, and [PRIVACY.md](PRIVACY.md) before you publish anything about a named person. Public pages are in Czech.

## Where changes belong

- Ingestion and time boundaries live in `slantindex/schedule.py` and `archive.py`. Count a slot on its Prague start date. Calculate elapsed time in UTC. Preserve accepted corrections on refresh.
- Editorial records and revisions live in `editorial.py`. The scoring and interval allocation in `analysis.py` are shared by the HTML and JSON views. Apply role filters after allocating airtime.
- `release.py` builds the public snapshot. Check each exported field, including nested evidence, before introducing new private editorial fields. Check profile, episode, download and history views when changing publication rules.
- Keep the curated institutional research in `data/research/institutions.json`. Each entry links the organization's own work and a dated broadcaster source. A profile by itself contributes no measured minutes or political score.
- Change the Astro components under `site/src/` for presentation. Regenerate the release to change its data. Generated JSON, databases and build products are excluded from version control.

## Task map

- **Guest card.** Text in `data/research/public-guest-profiles.json`, image credit in `data/research/profile-images.json`, portrait in `site/public/profily/<id>.webp`. A card holds prose only. A score needs an approved assessment record in `editorial.py`.
- **Field in `/summary.json`.** Change `site/src/pages/summary.json.ts`, `verify_summary` in `scripts/verify_release.py`, `scripts/check_summary.py` and the table in `docs/public-data.md`. Change `site/src/pages/llms.txt.ts` if it names the field.
- **Another station.** The CLI and the builders accept only `cro-plus` (`schedule.STATION`). Replace the Plus-specific constants first.
- **Fast checks.** `python3 -m unittest discover -s tests` takes about 3 s. The offline release and verifier commands in TESTING.md take about 2 s. The Astro build needs `npm ci`.

## Verification

Use [TESTING.md](TESTING.md) for the observed and synthetic builds. For a calculation change, include a small example with the expected result worked out independently. For a data import change, check repeat runs and failed refreshes against the same database. Use disposable databases for CLI tests.

The compact public contract and an example tracing a number to its sources are in [docs/public-data.md](docs/public-data.md). Keep the homepage, `/summary.json` and `/llms.txt` consistent in both build modes.

The independent verifier in `scripts/verify_release.py` reads public files only. Keep its reference calculation independent of the production implementation. The documented offline commands in TESTING.md exercise both release modes without installing Node. Observed daily JSON packets and their HTML pages share `site/src/lib/days.ts`. The optional reviewed schedule projections under `data/research/schedules/` contain the whitelisted public fields for a complete audit period.

For guest and institution research, work from broadcaster text and credited appearances. Do not analyse, transcribe, download or compare audio. Keep existing evidence intact. Public guest cards cite the specific edition and describe the capacity in which a public figure appeared. These cards contribute no minutes or scores. Show the owner, reason and source of an assessment on each axis before publishing its value. Reuse only verified portraits and logos with their image credits.
