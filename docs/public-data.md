# Reading a published SlantIndex snapshot

Start with `/summary.json`. All routes below are static files on the same host as the dashboard. Check `mode` and the inclusive Prague dates before citing any figure. A demo is synthetic. A staging period can differ from the live period.

| Field in summary version 1 | Meaning |
| --- | --- |
| `dataSha256` | SHA-256 of the published `/data.json` response body. Compare the exact bytes before reformatting the JSON. |
| `axes.economic`, `axes.cultural` | Station overview for external voices, weighted by time. `index` is a number from −2 to +2 or null. `coverage` is a fraction from 0 to 1 or null when there is no denominator. `reasons` lists failed publication conditions. |
| `schedule` | Days with a recovered schedule and the number of scheduled entries in the period. |
| `matched` | Distinct public recording matches and their scheduled airings, including repeats. |
| `archiveClips` | Editions with separately archived contributions, edition-to-clip links and distinct clip source URLs. A clip reused in two editions adds two links. |
| `auditedSample` | Curated observed window with attributable external participants. Guest and recording counts are distinct within the window. Estimated minutes can include interviewer questions. Null means this build has no matching aggregate audit. |

The homepage and the summary read the same release. To trace one recording in an observed build, use the published snapshot and preserve both source URLs. Where an edition lists guests on a separate broadcaster page, `broadcasts[].creditSource` and `recording.credit_source` point to that introduction. Replace the host with the deployment under review.

```sh
curl -fsS "$SITE/summary.json" | jq '{mode, period, axes, matched, auditedSample}'
curl -fsS "$SITE/data.json" | jq '.broadcasts[] | select(.show == "Interview Plus") | {topic, recording: .source, airings: [.slots[] | {start, end, repeat, schedule: .source}]}'
```

When a recording has sourced guest credits, `broadcasts[].listedGuestCount` and SQLite `recording.listed_guest_count` give their total, including station contributors and participants counted without a public credit by name. An omitted field (SQL NULL) means credits have not been recorded. Distinct people across recordings and credited airtime require separate evidence.

Where an airing has audio evidence for both ends of an interview, `broadcasts[].slots[].interviewCues` gives the original audio URL, its SHA-256 and paired introduction and farewell windows in seconds from the start of that file. The show directory links directly to these windows. SQLite exposes the same values in `interview_cue`, keyed by airing ID and interview ordinal. The summary's `interviewCues.airings` and `interviewCues.interviews` count the documented pairs for this build. These listening cues can include the presenter's voice. The calculation of credited minutes is independent.

An organization's appearance count measures appearances in a documented capacity. A policy citation alone supplies no airtime. Pending proposals never fill a missing index. See [methodology](../METHODOLOGY.md) for the threshold and [testing](../TESTING.md) for builds from local inputs.

The same build publishes `/slantindex.sqlite`. The file contains broadcast and organization data from the public release. In a demo, `axis` contains the synthetic dashboard results and the observed recording catalogue is empty. In an observed release, this query gives one row per organization regardless of how many times an episode aired.

```sql
SELECT a.organization, COUNT(DISTINCT a.recording) AS recordings, COUNT(*) AS airings
FROM affiliation AS a JOIN airing AS b ON b.recording = a.recording
GROUP BY a.organization ORDER BY airings DESC, a.organization;
```

Read `sample` for distinct guests in the whole window, `show_sample` for the same measures per programme, and `organization_minutes` for attributed airtime. Guests can appear on several programmes. The optional `broadcasts[].clips` and SQLite `clip` table link separately published excerpts. Their archive length is in seconds and is never added to the airtime denominator. Joining a panel's whole duration to each organization would count it several times. The `axis` table uses SQL NULL for a withheld index. `research_coverage` keeps approved evidence and the hypothetical inclusion of pending proposals in separate rows. Rebuild with `python3 scripts/export_public_sqlite.py data.json slantindex.sqlite`.

## Updating research independently

A build can take a reviewed research directory from outside the checkout. Its layout matches `data/research/`. The archive of daily counts is a separate input. A monthly audit is attached only if its dates and daily counts match the archive used in that build.

```sh
python3 -m slantindex.release --mode observed --to 2026-11-27 \
  --months "$ARCHIVE_DIR" --research-dir "$RESEARCH_DIR" --out site/src/generated/release.json
(cd site && SLANTINDEX_MODE=observed npm run build)
python3 scripts/check_links.py site/dist
```

Supply a complete, reviewed snapshot. Keep its immutable version or checksum with the published release. The repository directory is the default for CI. Fetching and approving the next dataset are separate operational steps.

Short archive recordings matched inside a show use `excerpts[]` in the public JSON. The show directory links each introduction and farewell to the archived audio. For verification, each record includes the scheduled slot ID, official schedule, clip and aircheck URL and SHA-256. SQLite exposes those records in `excerpt` and their listening windows in `excerpt_segment`. In `/summary.json`, `excerpts.recordings` counts clips and `excerpts.segments` counts bounded contributions. A joint interview contributes one segment. The inner verified interval (`core_seconds`) can include questions. The matched-episode totals and credited minutes are calculated separately.

For separately archived commentaries, `broadcasts[].creditAudio` identifies the complete edition. Each clip’s `creditCues` points to announcements in that edition. A `capacity` window introduces the author’s professional role. An `author` or `reader` window identifies the author speaking or another person reading the text. `summary.json` counts edition–clip pairs once per role under `clipCredits`. SQLite provides the individual windows and recording hashes in `clip_credit`.

`editionWindows` gives disjoint confirmed audio intervals in seconds from the start of `creditAudio`. SQLite exposes the same intervals in `clip_interval`. Each window links to the original edition from the show directory. Gaps remain unmeasured.

To reproduce the measured commentary coverage of repeated broadcasts, run the following command with the published research bundle and its matching public SQLite. The JSON result contains confirmed seconds on the archive edition’s time axis for each airing. Add `--details` for the individual clips. Add `--aircheck-dir PATH` to check the hashes of local hour recordings saved as `<slotId>.mp3`.

```sh
python3 scripts/check_commentary_repeats.py --research-dir "$RESEARCH" --sqlite site/dist/slantindex.sqlite "$RESEARCH/airtime/nazory-a-argumenty-reprizy-2026-11.json"
```

Each excerpt segment exposes the measured parts of its interview core on the station-hour recording in `aircheckWindows` and SQLite table `excerpt_aircheck_interval`. The show directory links to the first confirmed second. When the archive joins two scheduled hours, the segment can override the excerpt’s default with its own `aircheck` URL, SHA-256, slot ID and scheduled start. Each SQLite interval includes its source hour. `coreSeconds` counts the union on the archive time axis.

Interview cue windows can include the documented editorial roles and `verifiedCoreSeconds`. This duration counts the union of matching reference audio between the end of the introduction and the start of the farewell, including questions. Documented embedded recordings are subtracted from the matched seconds. Their archive windows are available in `recordedInsertWindows` and the SQLite table `interview_insert`. A continuation beyond the main archive may use a separate recording. In that case `windows[].recording` provides its own URL and SHA-256, and both cue pairs refer to that file. SQLite stores the effective audio URL and hash on each `interview_cue` row. For each measured interview, `matchedReferenceWindows` lists the matched half-open ranges clipped to its core, in seconds from the start of the relevant archive recording. Count their union and subtract its overlap with the recorded inserts. An empty list means zero matched seconds. `aircheck` identifies the station recording used for comparison by URL and SHA-256. SQLite exposes the same ranges and station recording in `interview_match` and `interview_aircheck`. A shared interview contributes once. Missing interval evidence leaves the duration absent. The summary exposes the count and sum under `interviewMeasurements`. SQLite exposes `interview_role` and `interview_measurement`, keyed to the scheduled airing and interview ordinal.

To verify an observed build against a specific research checkout, run the following from the implementation checkout. This also checks both JSON downloads and the SQLite file. The research comparison rebuilds the public research fields using an empty in-memory database. Pass `--months` if the edition used a different monthly schedule archive.

```sh
python scripts/check_summary.py site/dist --research-dir ../slantindex/data/research
```

Direct station-hour evidence is available under `stationCues` in the observed release. Each airing has its scheduled start, daily programme, original ČRo Plus hour, SHA-256 and paired windows in seconds from the start of that hour. The summary counts airings and contributions. SQLite exposes `station_hour` and `station_cue`. Named participants and role sources stay in the research bundle. These observation counts are independent of credited minutes.

A commentary link can carry an optional `authorRole` with the documented editorial relationship of its author and the supporting URL. The author can have a separate reader on air. For each edition–clip pair, `clipAuthorRoles` in the summary counts the author once, including an `undocumented` count. The SQLite table `clip_author_role` contains only sourced relationships. These fields do not allocate airtime or enter either score.

When a verified clip materially differs from its introduction, `announcementConflict.announcedTopic` preserves the theme that was announced. The clip topic describes the recorded content. The `intro`, `content` and `exit` windows use the edition’s `creditAudio` clock. The summary counts these discrepancies under `clipTopicConflicts`. SQLite provides the same evidence in `clip_announcement_conflict`.

## Verifying an edition without the private database

The Czech guide at `/overeni/` links to a standalone Python 3.11+ verifier. Run it on the exact files you downloaded. It uses the standard library and the IANA timezone database. The JSON result includes the SHA-256 of the input bytes. `--summary` checks the digest, dates and headline values against that edition's summary. Keep the files and digest with a citation.

```sh
curl -fsS "$SITE/data.json" -o data.json
curl -fsS "$SITE/summary.json" -o summary.json
python3 scripts/verify_release.py data.json --summary summary.json
```

| Evidence | Independent check |
| --- | --- |
| Observed schedule | The dated November edition includes every source slot, projected to ID, offset timestamps, schedule title, edition ID and repeat flag. Recount Prague starts, union elapsed intervals in UTC and match individual catalogue entries by transmission ID. |
| Observed external airtime | Group `airtime` rows with `externalGuests > 0` by show or recording. A confirmed appearance can have zero credited minutes. `slotId` links to a catalogue airing when matched. A guest count of zero means no external appearance entered the credit calculation for that term. |
| Named editorial records | Recalculate both axes and weightings in the six station role selections from the published credits and the public assessment valid on the episode date. Segment boundaries of real people stay private. |
| Fictional example | Independently allocate the published segments before filtering roles. The verifier then checks credits, minutes at each score, reviewed and scored coverage, original appearances, sensitivity bounds and the publication thresholds. |

For the observed archive, `/den/YYYY-MM-DD.json` is the small evidence packet for one Prague date in the release. `entries` holds that daily schedule response's public projection when available. `airings` contains only the matches starting on that day, with recording and schedule source URLs. `null` timing fields mean there is no audit for that match. A zero-minute row has a reviewed ledger entry. In the November baseline, the airing of *Peníze a vliv* on 24 November at 11:10 has one external participant and zero credited minutes. The month has 498 airings with an external appearance and 497 with a positive duration.

For a rolling edition, `scheduleEntries` includes each selected day for which a reviewed item list exists. A day can have archived counts and a missing item list. Overlapping daily and monthly projections must agree. An individual daily file can supply a previously missing schedule day. A change of dates requires a separate participant audit before an aggregate can be published.

`programmePresenters` optionally maps a Prague date to reviewed moderator credits with `slotId`, `name`, `quote` and the daily programme `source`. A slot with co-presenters has one row per person. The daily JSON packet includes the list for that date. These credits describe the planned role independently of edition matching, guest counts and scoring. Source replay checks presenter and unmatched-edition candidate quotations against the corresponding schedule item.

The archive also links reviewed daily schedules outside the monthly edition. These packets have `outsideWindow: true`. In `data.json`, the optional `additionalSchedules` object maps each date to its schedule counts, source entries and matched recordings. A single-day CSV in `data/research/schedules/daily/` uses the same columns as a reviewed monthly projection. The builder compares its counts with any existing monthly archive row for that date. Use the verifier's `--day` option to compare an additional day with the broadcaster.

The monthly station figures use the edition dates. For other reviewed days in SQLite, query `additional_day`, `additional_schedule_entry` and `additional_recording_match`. Join the latter two on `(day, id)` to trace a recording to its schedule entry. Guest minutes require a separate airtime review.

A reviewed appearance can carry `premiereSlot`, a link to the original Plus transmission. `airtime[].kind` preserves the audit's broadcast type. The verifier checks the unique `first` marker against the earliest documented transmission of the recording, the dated edition credit and an explicit non-repeat flag in the public schedule. A programme ID can recur across editions, so the join uses the matched transmission ID. Only appearances with an applicable published score count towards the premiere threshold, once per guest and edition on each axis.

A matched transmission can carry `programmeQuote`, an excerpt from its ČRo schedule description. If the descriptions agree and ČRo did not mark the later transmission as a repeat, `repeatCandidateOf` may point to the earlier transmission of the same edition. The catalogue and daily packets preserve the original `repeat` flag. A candidate does not change repeat counts or grant airtime weight. The source verifier checks the quotation and the equality of the two descriptions against the daily ČRo response.

An observed window without an airtime audit can publish `textReviews.decisions` for catalogue editions matched to the schedule and `textReviews.assessments` for linked approved assessments and approved profiles of public institutions. A profile without a linked contribution must be in force at the end of the window and has no weight in the station calculation. Each decision preserves the edition credit URL, cited passage, author, axis and revision. Its `recording` links to the catalogue and its `slots` list of weighted terms is empty. The same records are available in SQLite through `reviewed_appearance` and `public_assessment`. These decisions carry no airtime weight. The station index and its coverage still require an audited denominator.

A decision with `status: "relevant"` and `assessment: null` documents relevance without an applicable published assessment. In an audited window its credited weight remains in the axis denominator, under `missing.insufficient`.

An editorial relevance correction appends a full appearance decision with the same edition, date, guest and axis, the next `revision`, its `previousRevision` and a public `correctionReason`. Use `correctionSource` if the direct evidence for the change differs from the appearance evidence. The current decision alone supplies the calculation. When it has corrections, its `corrections` array records each revision, previous and current status and assessment references, decision date and origin, reason, and source. The same history is included in the decision document in SQLite. Retain the analysis evidence in the editorial records and remove superseded sensitive material when required by the withdrawal policy.

Resolve a correction's assessment references against `textReviews.assessments` and `textReviews.historicalAssessments` (`public_assessment` and `historical_assessment` in SQLite). The historical collection includes still-public assessments referenced only by the correction chain and expired institutional assessments that are no longer linked to a contribution in the window. It does not contribute to assessment counts or station calculations. A reference to an assessment removed from publication is null in newer exports. Each retained record carries the latest public revision of that assessment and any assessment-level corrections.

An assessment correction appends the full approved assessment with the same ID, subject, organization and axis, the next `revision`, its `previousRevision`, a `correctionReason` and a direct `correctionSource`. The current revision supplies the score for editions within its effective interval. The public assessment includes a `corrections` array with the old and new revision, status, score and interval in `from` and `to`, together with the decision date, origin, model or reviewer, methodology version, reason and source. The assessment page and SQLite document show the same history. A documented change in the subject's position uses a separate assessment interval.

The same export includes `textReviews.unmatchedEditions` for dated, reviewed interviews with a public guest credit and an unknown station slot. Join their `source` to `textReviews.decisions[].recording`. In SQLite, join through `reviewed_edition.source`. A null `matched_recording` means the edition appears only among text reviews. It has no row in `recording` or `airing` and contributes nothing to the schedule match counts.

An unmatched edition may include `programmeCandidates`, each with the schedule entry `id` and a passage from its description. Join each candidate to `scheduleEntries[edition.date]` or the SQLite table `reviewed_programme_candidate`. These entries identify possible programme blocks for further verification. They give no evidence of an original airing, repeat or airtime weight.

To compare with ČRo directly, request one date. To replay the source comparison offline, pass a saved original daily response, or a directory of `YYYY-MM-DD.json` responses for all recovered dates. A mismatch can reflect a subsequent broadcaster update or an accepted editorial correction. The verifier exits nonzero and reports the differing field.

```sh
python3 scripts/verify_release.py data.json --day 2026-11-24
python3 scripts/verify_release.py data.json --day 2026-11-24 --schedule-file 2026-11-24.json
python3 scripts/verify_release.py data.json --schedule-dir "$SAVED_DAYS"
```

The public station aggregate does not disclose the identities needed to deduplicate guests across interviews. Numerical agreement cannot establish that a guest represented an organization or that a policy citation supports its assigned score. Follow the recording, introduction and cited position for those checks. The verifier checks the current station window. In the demo it also reconstructs each filtered detail view and the daily station and programme trend values, including withheld points. In observed editions it checks the elapsed calendar windows. Historical named credits can lack the boundaries needed for full replay. Browser tests cover navigation and presentation.

The optional `programmeInventory` groups by the broadcaster's original schedule title. Use `schedule_entry` and `programme_inventory` in SQLite for the same source rows and title counts. The curated recording catalogue may group several schedule titles under one programme. Older version-1 releases predate the additional audit evidence. When that evidence is absent, the verifier reports which input it needs.

The daily JSON also selects the full-publication entries from `excerpts` and `stationCues` for that Prague date. A segment continued in another station hour uses its own `aircheck.slotId`. Daily HTML links those schedule rows to the specific listening windows, including hours without a matched full recording. Partial evidence does not increment the matched-recording count.
