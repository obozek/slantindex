# Testing SlantIndex

Run the commands from the repository root. CI uses Python 3.12, Node.js 24 and Ubuntu 24.04. The Python suite uses the standard library and the Europe/Prague time zone.

## Python suite

```sh
python3 -m unittest discover -s tests -v
node --test tests/corrections.test.mjs
```

| Suite | What it exercises |
| --- | --- |
| `tests/test_public_verification.py` | Independent verification of public schedules, station and detail indices, historic demo points, intentionally corrupted outputs, and replay after a failed evidence refresh |
| `tests/test_schedule.py` | Local day boundaries and DST, interval union, midnight carryover, repeated imports, manual corrections, duplicate IDs and missing fields |
| `tests/test_analysis.py` | Hand-calculated indices and threshold boundaries, overlapping segments, repeats, role filters, historical score revisions, source selection and import rollback |
| `tests/test_release_boundaries.py` | Database output collisions, archive provenance and partial failure, public evidence fields, publication windows and stale deployment assets |
| `tests/test_institutions.py` | Profile IDs, required text, parsable example dates, HTTPS links and the broadcaster hostname |
| `tests/test_research_window.py` | Coverage with pending or conflicting evidence, public broadcast ledger and monthly totals |

The profile test checks the structure of citations. A reviewer still needs to open the sources and verify the affiliation, date and description. The Python suite does not contact ČRo or Cloudflare.

## Static site and browser

Install frontend dependencies and the same Chromium driver as CI. Use an isolated Python environment for Playwright.

```sh
(cd site && npm ci --no-audit --no-fund)
python3 -m venv build/browser-venv
build/browser-venv/bin/python -m pip install playwright==1.55.0
build/browser-venv/bin/python -m playwright install chromium
```

Build and check each mode in turn. The inputs and `site/dist/` are shared paths. If the build mode differs from the data mode, Astro rejects the build.

```sh
python3 -m slantindex.release --mode observed --latest-archived
(cd site && SLANTINDEX_MODE=observed npm run build)
build/browser-venv/bin/python scripts/browser_check.py site/dist

python3 -m slantindex.release --mode demo
(cd site && SLANTINDEX_MODE=demo npm run build)
build/browser-venv/bin/python scripts/browser_check.py site/dist
```

The browser script starts its own local server and checks desktop (1280 px) and mobile (390 px). Both modes check keyboard access, gauges, page width and the archive. In observed mode it also verifies the institutional profile links in the rendered directory. In demo mode it checks institution counts, pictograms and navigation to shows and historical windows, then follows a chart bin through a broadcast and a score to its evidence. Screenshots are written to `build/screenshots/`. To inspect the last build manually, run `(cd site && npm run preview)`.

## What a green PR verifies

GitHub runs the build matrix, uploads each static site and its screenshots, and dry-runs both Cloudflare targets against the observed site. See [.github/workflows/check.yml](.github/workflows/check.yml). These checks do not call the live schedule API, validate real deployment credentials, issue a certificate, or reach a deployed hostname. The post-deployment HTTPS check compares the homepage, data download and fingerprinted frontend assets. It runs on the production Worker after a stable release. To check the separate staging Pages project after its build succeeds, run `python scripts/verify_deployment.py site/dist https://staging.slantindex.tap2.dev <commit>` against the observed artifact.

The rendered link checker validates internal pages and fragments in both builds. It runs during `npm run build`. To repeat it against existing output, run `python scripts/check_links.py site/dist`. The Pages verification procedure also exercises both canonical HTTPS deployments. [Pages runbook](docs/cloudflare-pages.md)

The same rendered check compares every value in `/summary.json` to `/data.json`, checks the mode and dates in `/llms.txt`, and resolves its links in the built site.

The demo CI job also runs `python -m scripts.check_methodology_site`. It renders the four-guest arithmetic fixture in an isolated Astro directory, verifies its private numerical result and opens the release in Chromium to check that the public gauge withholds the index.


## Matching a recording against a station aircheck

Install NumPy and FFmpeg only for this optional research step. Give the script the downloaded original programme and the hourly recording of the station being checked.

```sh
python3 scripts/compare_audio.py episode.mp3 aircheck.mp3 --anchors 45 150 360 540 720 900
```

Each row locates an eight-second excerpt independently. Repeated similar offsets provide evidence that the recordings share content. Compare a different station or date as a control. Similarity from a single excerpt is insufficient for attributing airtime. An edited rebroadcast can have several offsets. Check both ends of a contribution before assigning its duration.

For a machine-readable comparison, pass a minimum similarity to `--summary-json`. The example searches consecutive eight-second windows and includes the last usable whole-second start.

```sh
python3 scripts/compare_audio.py episode.mp3 aircheck.mp3 --scan --summary-json 0.60
```

The JSON includes SHA-256 hashes of both inputs and the counts of searched and matching probes. Each interval joins touching or overlapping matches with the same measured offset. Start and exclusive end are seconds from the beginning of each file. Gaps and changes of offset produce separate intervals. With `--anchors`, the summary searches each distinct start once. A matching interval can contain multiple speakers, announcements or music.

## Independent public arithmetic and source replay

`npm run build` creates the public SQLite file and invokes the rendered checks for links, daily JSON packets, the summary digest and the standalone verifier. To check calculations alone with no Node dependencies:

```sh
python3 -m slantindex.release --mode observed --latest-archived --out build/observed.json
python3 scripts/verify_release.py build/observed.json
python3 -m slantindex.release --mode demo --to 2026-11-27 --out build/demo.json
python3 scripts/verify_release.py build/demo.json
```

The reference calculation in `scripts/verify_release.py` intentionally imports no application code. Keep it independent of `analysis.py`. A change to a score rule needs an independently worked expected value. The verifier runs in the ordinary build. The tests also alter individual fields in otherwise plausible releases and require verification to fail.

To reproduce the public schedule evidence CSV from saved broadcaster responses, run the command below with a new output path. It reads only the fields listed in the [public contract](docs/public-data.md). It stages the entire range before replacing the destination. The original descriptions, personal credits and media are excluded.

```sh
python3 -m slantindex.schedule_evidence "$SAVED_DAYS" --from 2026-10-29 --to 2026-11-27 --out /tmp/schedule-evidence.csv
cmp /tmp/schedule-evidence.csv data/research/schedules/2026-11-27.csv
```

To scan the programme for explicit guest cues and possible repeat matches, use the same saved responses:

```sh
python3 -m slantindex.programme_candidates --from 2026-11-04 --to 2026-12-03 \
  --schedule-dir "$SAVED_DAYS" --out /tmp/plus-programme-candidates.json
```

Omit `--schedule-dir` to read the live text programme. The output contains programme row IDs and source links. Guest cues and repeat suggestions still require editorial verification.

The browser journeys open each curated institution from the directory, check both axes and follow the primary evidence. When public guest cards are present, they check the guest portrait, both axes, the linked institution and viewport width.
