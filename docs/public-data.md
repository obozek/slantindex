# Reading a published SlantIndex snapshot

Start with `/summary.json`. All routes below are static files on the same host as the dashboard. Check `mode` and the inclusive Prague dates before citing any figure. A demo is synthetic. A staging period can differ from the live period.

| Field in summary version 1 | Meaning |
| --- | --- |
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

When a recording has a sourced guest list, `broadcasts[].listedGuestCount` and SQLite `recording.listed_guest_count` give the number listed for that recording, including station contributors. An omitted field (SQL NULL) means the list has not been recorded. Distinct people across recordings and credited airtime require separate evidence.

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

Interview cue windows can include the documented editorial roles and `verifiedCoreSeconds`. This duration counts the union of matching reference audio between the end of the introduction and the start of the farewell, including questions. Documented embedded recordings are subtracted from the matched seconds. Their archive windows are available in `recordedInsertWindows` and the SQLite table `interview_insert`. A continuation beyond the main archive may use a separate recording. In that case `windows[].recording` provides its own URL and SHA-256, and both cue pairs refer to that file. SQLite stores the effective audio URL and hash on each `interview_cue` row. A shared interview contributes once. Missing interval evidence leaves the duration absent. The summary exposes the count and sum under `interviewMeasurements`. SQLite exposes `interview_role` and `interview_measurement`, keyed to the scheduled airing and interview ordinal.

To verify an observed build against a specific research checkout, run the following from the implementation checkout. This also checks both JSON downloads and the SQLite file. The research comparison rebuilds the public research fields using an empty in-memory database. Pass `--months` if the edition used a different monthly schedule archive.

```sh
python scripts/check_summary.py site/dist --research-dir ../slantindex/data/research
```

Direct station-hour evidence is available under `stationCues` in the observed release. Each airing has its scheduled start, daily programme, original ČRo Plus hour, SHA-256 and paired windows in seconds from the start of that hour. The summary counts airings and contributions. SQLite exposes `station_hour` and `station_cue`. Named participants and role sources stay in the research bundle. These observation counts are independent of credited minutes.

A commentary link can carry an optional `authorRole` with the documented editorial relationship of its author and the supporting URL. The author can have a separate reader on air. For each edition–clip pair, `clipAuthorRoles` in the summary counts the author once, including an `undocumented` count. The SQLite table `clip_author_role` contains only sourced relationships. These fields do not allocate airtime or enter either score.

When a verified clip materially differs from its introduction, `announcementConflict.announcedTopic` preserves the theme that was announced. The clip topic describes the recorded content. The `intro`, `content` and `exit` windows use the edition’s `creditAudio` clock. The summary counts these discrepancies under `clipTopicConflicts`. SQLite provides the same evidence in `clip_announcement_conflict`.
