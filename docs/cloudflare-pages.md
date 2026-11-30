# Deploying SlantIndex

## Custom domains

GitHub Actions deploys the observed build to `staging.slantindex.tap2.dev` after a push to `main`. Publishing a stable GitHub Release deploys the observed build from the release tag to `slantindex.tap2.dev`. Both paths require passing observed and demo checks, the repository variable `SLANTINDEX_CUSTOM_DOMAINS=true`, and the Actions secret `CLOUDFLARE_API_TOKEN`. The [workflow](../.github/workflows/check.yml) downloads the tested artifact and checks the public files over HTTPS. See the [repository deployment settings](../README.md#optional-custom-domain-deployment) for credentials and target configuration.

## Separate Pages sites

| Pages project | Data mode | Public HTTPS hostname | Private D1 binding |
| --- | --- | --- | --- |
| slantindex-plus | observed | https://slantindex-plus.pages.dev | CORRECTIONS → slantindex-plus-corrections |
| slantindex-plus-demo | demo | https://slantindex-plus-demo.pages.dev | none |

Both projects use the connected obozek/slantindex repository, root directory, destination site/dist, Node 24 and Python 3.12. The selected release branch is release/pages. Preview builds and automatic production builds are disabled on these projects. The release branch combines the verified application revision with the reviewed public research inputs. Advance it with a fast-forward or an ordinary merge, wait for the observed and demo CI checks, then trigger the two builds in Pages. The code and dated research pull requests remain independently reviewable. The only dynamic route is /api/corrections. All reader pages, assets and downloads are precomputed.

## Build and verify

Observed build command on Pages:

```sh
python3 -m slantindex.release --mode observed --latest-archived && cd site && npm ci --no-audit --no-fund && npm run build
```

Demo build command:

```sh
python3 -m slantindex.release --mode demo && cd site && npm ci --no-audit --no-fund && SLANTINDEX_MODE=demo npm run build
```

Set PUBLIC_CORRECTIONS_ENABLED=true in the observed project's production build environment and bind its private D1 database. Apply deploy/corrections.sql before activating intake. Inspect the build's commit and deployment state in the Pages project. Re-run the browser journeys on the canonical hostnames after publication:

```sh
python scripts/browser_check.py site/dist --url https://slantindex-plus.pages.dev
python scripts/browser_check.py site/dist --url https://slantindex-plus-demo.pages.dev
```

## Apply a correction

Open the project's private D1 console to inspect pending submissions. The form collects the disputed page, date of the release, explanation and optional public evidence URL. It returns an opaque receipt. Request content and addresses are excluded from the public export. The global rate limit requires no visitor identifier. Expiry runs on intake. During idle periods the operator can use D1 to purge expired submissions with the same predicates as the function. Avoid including request contents in logs and tickets.

Verify the evidence, then apply the decision to the persistent source SQLite database. Configure CLOUDFLARE_ACCOUNT_ID and a D1-scoped CLOUDFLARE_API_TOKEN on the operator's private host. For a verified repeat override, the change file has source_id, previousRepeat (boolean or null), repeat (boolean), and source (HTTPS). For a change to a role, assessment or affiliation use a pack field containing the verified next revisions.

```sh
python -m slantindex.corrections --db build/slantindex.sqlite "$RECEIPT" accepted --reason "$EDITORIAL_REASON" --change /private/reviewed-change.json
python -m slantindex.corrections --db build/slantindex.sqlite "$OTHER_RECEIPT" rejected --reason "$OTHER_REASON"
```

The local decision and its changes commit atomically. The remote acknowledgement follows. Retrying after a network interruption checks the saved target, release, reason and change digest. Refresh the affected monthly archive with slantindex.history against the same database, regenerate affected aggregate inputs and review the rebuilt pages before updating Pages. A withdrawal involving personal data requires removal of accessible previous deployments containing it.

## Release boundaries

Real named editorial packs require a private privacyDecision with reference, controller, purpose, lawfulBasis, retention and reviewer. A personal assessment additionally requires sensitiveBasis and its own personalDecisionReference. Withdrawal records and private proposals are excluded from publication. Rendering the current revisions additionally requires a private approvals file keyed by kind/id with digest, reviewer, decisionReference and formats containing both pages and download. The reference identifies the editor's underlying purpose, retention and disclosure decision. Changed digests require fresh review. The public builds here use the versioned non-personal schedule and curated research aggregates, with no approvals file or named SQLite database in CI.

The dedicated staging Pages project `slantindex-staging` builds the observed site from `main`. Its hosts are https://staging.slantindex.tap2.dev and https://slantindex-staging.pages.dev. Preview branches are disabled. Keep the alternative Actions Worker deployment disabled on this hostname while Pages owns it.
