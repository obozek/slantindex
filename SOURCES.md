# Broadcast sources and import

| Source | What it establishes |
|---|---|
| [Czech Radio schedule](https://program.rozhlas.cz/program/html) | The planned station, time, show and sometimes participants. Schedules can change. |
| [mujRozhlas episode archive](https://api.mujrozhlas.cz/episodes) | Show and episode IDs, descriptions, times and available recordings. A show’s station label alone cannot confirm a particular broadcast. |
| Episode page or recording | Who appeared, their role, whom they represented and sometimes the length of their segment. An article byline establishes authorship of the text. |

## Import

1. **Read the full schedule.** `import --station cro-plus --from YYYY-MM-DD --to YYYY-MM-DD` includes both dates. The importer records progress and errors per day, refreshes the last seven days for corrections and can rerun any older range.
2. **Match each broadcast to an episode.** Use an ID or link first. Otherwise compare show, time, duration and description, accepting only a unique match. Look before the requested window for a repeat’s first broadcast. Flag edits, ambiguous matches and unknown first-air dates.
3. **Record participants and roles.** Use structured credits first. Czech cues such as *hostem je* (“the guest is”) and *moderuje* (“hosted by”) help distinguish guests and presenters. Keep the passage and link for each assignment. An editor resolves ambiguous credits. Store genre on the show. For each appearance record the on-air role and the person’s capacity at the time, such as outside expert, staff journalist or politician. For politicians, record the party represented and government or opposition status where documented. Leave unknowns open.
4. **Keep enough to replay the import.** Store each distinct response privately with URL, retrieval time, HTTP status, content hash and parser version, subject to the retention policy. Use conditional requests, bounded concurrency and `Retry-After`. Check terms of use before bulk retrieval. Keep editorial corrections separately with a reason and source. They take precedence on rebuild and survive re-import.
5. **Measure coverage.** By station and genre, report schedule days and minutes recovered, broadcasts matched, episodes with known participants and durations estimated. Report rolling news blocks separately. Test on saved fixtures and investigate sudden drops before release.

Use structured credits or attributable passages in the broadcaster’s text to verify participation, role, representation and topic. Work from text throughout. Document the source URL, date, exact passage and locator where available. A policy document may support an organisation’s position. A separate episode source establishes which body a guest represented.

An automated reviewer may record a publishable decision directly when the evidence satisfies the rubric and the applicable publication decision. On each axis record subject, evidence, counterevidence considered, effective dates, score or unresolved status, reason, evidence hash, model and rule version, decision origin, revision and timestamp. Use a dated, attributable primary source for the assessed position. Relevance decisions cite the passage establishing the scope of the contribution. Conflicting evidence stays disputed and missing evidence stays unresolved. An automation must not promote all pending proposals as a batch solely because the owner has delegated approval.

Each public decision exposes its reason and source. Record corrections as revisions with the disputed value, replacement, evidence, reason and effective period. Rebuild the affected appearances, repeats, windows and exports. Verify the corrected result against the public evidence and preserve withdrawals as specified in the privacy policy.

## Pilot checks

- **Two guests and a repeat.** The episode description names both guests and mentions an earlier premiere. Expect two appearances in one original episode and a separate broadcast for the repeat. [Pro a proti](https://plus.rozhlas.cz/dan-ze-slazenych-napoju-snizi-obezitu-soudi-ekonom-napoje-za-nemuzou-mini-9324188)
- **Guest versus article author.** The introduction on 25 November 2026 names Daniel Prokop. Three people signed the article. Use the introduction for the guest credit and the Plus schedule to verify whether this station aired it. [Život k nezaplacení](https://radiozurnal.rozhlas.cz/danime-praci-ale-majetek-temer-vubec-cesko-je-v-tom-vyjimecne-rika-sociolog-9658893)
- **Archive coverage.** Compare every Plus show in the last complete week and one week near the start of the two-year history. Report missing episodes, incorrect identities and timing errors by genre. The completed two-week audit includes genre and show counts, overlapping starts and the limits of identity verification. [Pilot report](docs/archive-pilot.md)

For another Czech Radio station, try the same import with its station ID. For a different broadcaster, check one episode against its schedule before adapting the importer. Radio Prostor lists broadcast slots. Guest segment lengths and historical archive coverage still need verification. After adding a station, verify that the Plus results are unchanged. [Radio Prostor schedule](https://www.radioprostor.cz/program)


## Public evidence for a reviewed schedule window

The November research bundle includes the [whitelisted schedule projection](data/research/schedules/2026-11-27.csv) for all 30 daily responses. Each row identifies the source response day, transmission ID, timing with UTC offset, schedule title, edition ID when present and repeat flag. The date selects the same broadcaster API URL used by the daily importer. Descriptions and the broadcaster's person records stay outside this projection. The dated recording catalogue supplies a separate claim linking a recording to a specific transmission. The [replay instructions](TESTING.md#independent-public-arithmetic-and-source-replay) reproduce the CSV from saved responses.
