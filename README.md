# SlantIndex

SlantIndex studies who gets airtime on Czech Radio Plus. The site pairs the station schedule with archived recordings, documents organizational appearances and publishes indices when the evidence meets the methodology.

[Architecture](ARCHITECTURE.md) · [Product design](DESIGN.md) · [Archive pilot](docs/archive-pilot.md) · [Methodology](METHODOLOGY.md) · [Testing](TESTING.md)

## Verify a result

Start at `/overeni/` on the built site or run the independent verifier on a downloaded release. With the repository checkout, the observed baseline can be checked offline in two commands.

```sh
python3 -m slantindex.release --mode observed --latest-archived --out build/observed.json
python3 scripts/verify_release.py build/observed.json
```

Use `/summary.json` for the headline and snapshot digest. Each observed day has a smaller evidence file at `/den/YYYY-MM-DD.json`. The [public data contract](docs/public-data.md) covers units, nulls, direct comparison with ČRo, and which claims need editorial review.

## Dashboard preview

The example shows both 30-day indices and their history using the fictional demo dataset.

![Czech demo dashboard with economic and cultural gauges above the historical chart](docs/images/dashboard-demo.png)

[Screenshots of the 12 detail views](docs/dashboard-details.pdf) · [November airtime and score coverage](docs/november-score-coverage.md)

## Build the website

Use Python 3.11+ with the IANA timezone database and Node.js 24. Run the checks and generate the observed baseline before building Astro.

```sh
python3 -m unittest discover -s tests -v
python3 -m slantindex.release --mode observed --latest-archived
cd site
npm ci
npm run build
npm run preview
```

To build a particular research revision, pass its local checkout explicitly. From the application root, using a research checkout in the sibling directory `../research`:

```sh
python3 -m slantindex.release --mode observed --latest-archived --research-dir ../research/data/research
SLANTINDEX_MODE=observed npm --prefix site run build
python3 scripts/check_summary.py site/dist --research-dir ../research/data/research
```

Record the commit IDs of both checkouts along with the SHA-256 in the generated `summary.json`. The same end date can have multiple research revisions.

The [broadcast baseline](docs/broadcast-baseline.md) describes the dated recording matches. The public site lists the checked shows and sources at `/porady/` and the credited minutes for each broadcast at `/minuty/`.

The observed snapshot ends on the newest completed day in the versioned archive. The date range appears on the dashboard. The institution directory at `/instituce/` links editorially selected organizations to their own work and to dated examples from the broadcaster. These examples establish a guest's published affiliation. Calculating airtime and political scores requires separate broadcast and assessment evidence. For the labelled synthetic example, follow the demo export and matching Astro build command in [TESTING.md](TESTING.md).

## Import the Plus schedule

The command below bootstraps a real 30-day window in a separate database. Both dates are inclusive.

```sh
python3 -m slantindex import --station cro-plus --from 2026-10-29 --to 2026-11-27
python3 -m slantindex.release --mode observed --db build/slantindex.sqlite --to 2026-11-27
```

For subsequent runs, `python3 -m slantindex import` refreshes the last seven complete Prague days. The release builder uses a 30-day display window. To refresh the versioned archive used by CI, run `python3 -m slantindex.history --from YYYY-MM-DD --to YYYY-MM-DD` for the desired completed dates and commit the updated files in `data/archive/`. Use the exit status to gate publication. Re-run a failed range to retry it. The source API can revise old dates.

## Public deployments

The [observed site](https://slantindex-plus.pages.dev) and the [synthetic demo](https://slantindex-plus-demo.pages.dev) each run in their own Cloudflare Pages project. See [build settings, HTTPS verification and the private correction queue](docs/cloudflare-pages.md).

## Optional custom-domain deployment

If the repository variable SLANTINDEX_CUSTOM_DOMAINS is enabled, GitHub Actions deploys the optional Workers targets below. CI verifies the observed and demo builds, exercises both in Chromium and validates both Cloudflare configurations. Each deployment downloads the verified observed artifact from its own workflow run.

| Event | Destination |
| --- | --- |
| Push to the default branch (`main`), including a merged PR | https://staging.slantindex.tap2.dev |
| Published stable GitHub Release | https://slantindex.tap2.dev |
| Pull request, draft release or prerelease | No deployment |

The first deploy attaches the matching Workers Custom Domain. Configure the GitHub Actions secret `CLOUDFLARE_API_TOKEN` at repository level or in the `staging` and `production` environments. Grant Workers Scripts Edit for the configured account and Workers Routes Edit for the `tap2.dev` zone. The workflow checks the homepage, public JSON and frontend assets against the verified artifact over HTTPS. [Cloudflare CI authentication](https://developers.cloudflare.com/workers/ci-cd/external-cicd/github-actions/) · [Workers Custom Domains](https://developers.cloudflare.com/workers/configuration/routing/custom-domains/)
