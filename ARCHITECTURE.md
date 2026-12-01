# SlantIndex architecture

The public site is precomputed. Python runs on the import host, SQLite holds the private working data, and Astro converts a consistent export into static HTML and JSON. Dedicated Cloudflare Pages projects serve the observed site and the synthetic demo. A reader can open the site while the import host is offline.

```mermaid
flowchart TD
    Schedule["ČRo Plus daily schedule"] --> Import["Python importer"]
    Import --> DB["Private SQLite database"]
    Editor["Editorial corrections"] --> DB
    DB --> Export["Snapshot export"]
    Export --> Astro["Astro static build"]
    Astro --> Assets["Cloudflare Pages"]
    Reader --> Intake["Correction function"]
    Intake --> Queue["Private D1 queue"]
    Queue --> Editor
    Reader["Reader"] --> Assets
```

## Implemented path

| Boundary | Contract |
| --- | --- |
| Source → importer | One dated JSON response per station day. This version reads the Plus station code, transmission ID, UTC-offset start and end times, show ID, genre code and repeat flag. It discards descriptions, titles, person records and media. |
| Importer → SQLite | Validate the whole day before replacing it in one transaction. Store the URL, retrieval time and hash of the normalized projection. Rows are keyed by station, day and source transmission ID. An identical projection is a no-op. |
| Editor → SQLite | A repeat correction references a station and transmission ID, with a reason and source. The reviewed view applies the override. Refreshing or temporarily losing a slot preserves the decision. |
| SQLite → Astro | One read transaction produces a date-ordered JSON export, including absent days. A slot counts on its local start date. A carryover returned in the next day’s schedule still contributes coverage there. Coverage uses UTC elapsed seconds clipped to each Prague day, merging overlapping intervals. |
| Astro → Cloudflare | Both HTML and the downloadable JSON come from that export at build time. Deploy only `site/dist/`. The public read path has no database binding, server-side rendering or dependency on a live ČRo API. |

## Public verification boundary

The release can include a reviewed projection of every schedule slot for its audit period. The dated catalogue matches recordings by transmission, and the airtime ledger links an external participant count and minutes to that match. The daily HTML and small daily JSON both consume `site/src/lib/days.ts`. The digest in the station summary identifies the full public JSON used by that build. A change to presentation alone can leave the data digest unchanged.

The normal Astro postbuild creates SQLite and verifies the public files. The standalone Python verifier uses only published fields. It can compare an observed edition against independently obtained daily ČRo responses. The demo additionally discloses synthetic segment boundaries for replaying allocation, thresholds and trends. The [public contract](docs/public-data.md) describes the limits of each check.

## Operation

Bootstrap with the last 30 completed Prague days. Refresh the last seven days on subsequent runs, then export the entire display window. Each successful day commits independently. A failed refresh exits nonzero and retains the previous successful version of that day. Chain import, export, build and deploy on success so readers keep the last published build during a failure. Historical reruns accept explicit inclusive dates. The SQLite database belongs on persistent storage. A periodic runner and backups are deployment work for the import host.

## Data updates and releases

The initial observed baseline is a dated research snapshot. Additional historical data can be reviewed in a separate pull request against a compatible application version. Small synthetic inputs and expected calculation results belong with the code.

The current archive workflow runs on demand and uploads a temporary Actions artifact. Routine operation requires a scheduled importer with persistent SQLite storage and backups. Schedule changes can be ingested automatically. Editorial assessments retain their evidence, effective dates and approval history. Publish a versioned public export after validation, record its content digest with the application revision, and build staging from those inputs. A production release should promote that same verified pair. This lets the team replay a release after a source changes and restore a previous version.

## Computation and publication

The editorial store keeps immutable revisions of entities, shows, original episodes, broadcasts, credited segments and assessments. Overlapping segments are allocated in UTC before role or entity filtering. The recording date determines the applicable assessment and represented organization even on an edited repeat. The same Python summaries power Astro and the downloadable JSON. Person-level observed records require separate publication approval of each revision. Curated organizational citations, archive counts and dated aggregate research are reviewed release inputs.

The observed project accepts corrections through one Pages Function backed by a dedicated private D1 database. Accepted corrections update the source SQLite store before the next build. See the [Pages deployment and correction procedure](docs/cloudflare-pages.md).

[Product scope](DESIGN.md) · [Source and matching rules](SOURCES.md) · [Scoring rules](METHODOLOGY.md) · [Archive pilot](docs/archive-pilot.md)

## Required editorial contract

Store relevance independently of assessment, keyed by contribution and axis, with a reason, source and revision. Resolve an applicable edition or format rule to the underlying contribution and expose the rule reference. Previously imported records without an explicit decision are unresolved. Do not bulk-convert missing scores or historical aggregate minutes into exclusions. Derived monthly aggregates must be rebuilt from the corrected ledger or clearly labelled with their previous methodology version. Provide the credited, excluded, eligible and scored weights alongside every coverage figure.

Use one revisioned write path for batch imports and a future authenticated API. Source snapshots, evidence references, decisions and correction history allow a release to be reproduced with its data and methodology versions. A correction can change either the classification or the relevance decision independently. Verify individual pages, station index and downloads against the same revisions in CI.
