# SlantIndex

SlantIndex shows who gets airtime on Czech Radio Plus (ČRo Plus) and the publicly documented economic and cultural positions associated with those appearances. Readers can trace a station score back to the broadcasts, the people or institutions scored, and the evidence. The index describes the selection of voices. It does not measure what a guest said in a particular interview or how the interviewer treated them.

## Release plan

1. **Who appeared?** Cover every show on Plus over the last 30 complete days. Show names, roles, episode counts and source links. Mark gaps in the schedule and unknown guests. The first implementation PR includes the SQLite migration, parser fixtures and a two-week archive check. Importing identical data twice must preserve counts and manual corrections.
2. **How much airtime?** Add minutes for each broadcast, including repeats. A one-hour interview with one guest aired twice gives that guest 120 minutes and one original episode.
3. **Which positions received airtime?** Add the two station scores, evidence-backed profiles and a reader correction form. Each scored appearance identifies whose score it uses. [Scoring methodology](METHODOLOGY.md)
4. **How has the mix changed?** Extend coverage month by month to two years. Show a 30-day station trend and 90-day show trends. Add views by journalist, person and institution at this stage. A journalist’s guest list and their own on-air commentary answer different questions and appear separately.

## Data flow

Python imports the schedule, episodes, broadcasts and participants into SQLite. Each broadcast carries a station ID so another station can reuse the calculations. Astro builds the static site on Cloudflare. Role filters work from individual appearances and credited segments, so a guest with two selected roles counts once per episode. Overlapping minutes for that guest count once per broadcast. [Sources and import](SOURCES.md)

When the correction form launches, a Cloudflare Worker will validate and rate-limit submissions and store them privately in D1. An editor applies accepted corrections to the source SQLite database and rebuilds affected pages.

## Editorial data and review

The [profile and relevance specification](docs/profil-a-relevance.md) defines how to show a workplace, identify the subject of an assessment and decide whether an appearance belongs on an axis.

Import the broadcaster’s programme from the ČRo API. Keep original identifiers, Prague dates and the source of each match. Maintain versioned editorial records for the episode credit, the capacity in which the guest appeared, axis relevance and the dated assessment of the identified person or organisation. A profile is a view of those records. The same records feed the station calculation and the downloadable evidence. The index describes selection of voices within contributions relevant to the particular axis.

The initial writing interface is a batch of structured, versioned records imported transactionally into SQLite. A future authenticated editorial API or editor submits the same records to the same validator. Each write names the previous revision. Replaying a batch is idempotent and a stale edit returns a conflict. Reader correction requests enter the private intake queue. Keep personal contact information outside public Git history, snapshots and exports.

The scoring service may accept a sourced assessment or relevance decision without asking the project owner for each approval. Record whether the decision was automated or made by a named editorial role, the source passages actually checked, the applicable rule and its version, and when the decision was made. Existing subject-specific publication and withdrawal rules still apply. The owner can correct a decision afterwards. A later import preserves an explicit editorial correction until a subsequent documented revision supersedes it.

On a guest, episode or institution page, show the two axes separately. For a score, show the number, whose position it describes, its effective date, a short reason and a direct link to the supporting passage. On an appearance, show the role and source for representation separately. An exclusion displays **Mimo rozsah osy**, its scope, reason and source. An unresolved assessment displays **Čeká na posouzení**, **Nedostatek podkladů** or **Rozporné podklady**. Show relevant, scored, unresolved and explicitly excluded amounts on the methodology detail for each axis. Link the reader from an aggregate to the records behind its denominator and from a decision to its correction channel.

## Publication and corrections

- Before importing real personal data, document the purpose, lawful basis and retention for the fields collected. Before publishing the first named listing, publish a privacy notice and a working contact for corrections or removal. An email address is enough for the first release.
- Before recording or inferring political opinions about identifiable people, including sending identifiable material to a model for scoring, document the applicable legal basis and the conditions for that processing in `PRIVACY.md`. Development of the importer and scoring logic can use synthetic fixtures while that assessment is open. [GDPR, Articles 6 and 9](https://eur-lex.europa.eu/eli/reg/2016/679/)
- Publish institutional and party profiles with their sources. Assess personal profiles of politicians and other public officials individually. For other guests, the default is a sourced appearance record. Any institutional score shown belongs to the named institution. Every score used in a public index must be public and traceable.
- On withdrawal, remove the affected personal data from public pages, history, exports and earlier releases under our control. Rebuild the affected figures using the remaining publishable evidence. The notice explains how to request this and how long we keep submissions.
