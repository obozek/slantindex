# SlantIndex

SlantIndex studies who gets airtime on Czech Radio Plus. The site pairs the station schedule with archived recordings, documents organizational appearances and publishes indices when the evidence meets the methodology.

[Architecture](ARCHITECTURE.md) · [Product design](DESIGN.md) · [Archive pilot](docs/archive-pilot.md) · [Methodology](METHODOLOGY.md) · [Testing](TESTING.md)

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
npm install
npm run build
npm run preview
```

For 29 October to 27 November 2026, the [broadcast baseline](docs/broadcast-baseline.md) matches all 220 scheduled slots across three interview shows to 70 recordings. The public site lists each match and its sources at `/porady/`.

The observed snapshot ends on the newest completed day in the versioned archive. The date range appears on the dashboard. The institution directory at `/instituce/` links five editorially selected organizations to their own work and to dated examples from the broadcaster. These examples establish a guest's published affiliation. Calculating airtime and political scores requires separate broadcast and assessment evidence. For the labelled synthetic example, follow the demo export and matching Astro build command in [TESTING.md](TESTING.md).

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
