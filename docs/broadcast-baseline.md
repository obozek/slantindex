# ČRo Plus broadcast baseline

The original three-show benchmark covers 29 October through 27 November 2026, inclusive, in Europe/Prague. We selected three regular interview formats before counting organizations. The selection covers their entire scheduled output during the window. News, magazine programmes and other formats are outside this original sample. The expanded November catalogue also includes other interviews, debates and magazines. The [schedule inventory](../data/research/programy/2026-11-27.csv) shows the number of matched recordings and external guest broadcasts for each of the 71 schedule titles. The [monthly audit](november-score-coverage.md) gives the current totals.

| Show | Distinct interviews | Scheduled slots |
| --- | ---: | ---: |
| Interview Plus | 22 | 63 |
| Osobnost Plus | 26 | 80 |
| Pro a proti | 22 | 77 |

Each [reviewed record](../data/research/broadcasts/2026-10-29_2026-11-27.json) links the recording and stores the station's slot IDs, Prague timestamps and repeat flags. Dates on recordings are archive publication dates. We compared the format, topic and guest descriptions in the daily schedule with the broadcaster's episode metadata. Different edits of the same interview are represented by one recording. The same conversation sometimes has two slots marked as new. We preserve the source flags and count distinct conversations by recording. The September discussion of self-employment is included because the October schedule repeated it.

Organization counts include explicit professional or party affiliations in the interview introduction. A former employer, an organization merely mentioned in the discussion or an ambiguous affiliation is insufficient. An organization counts once per distinct episode and once per scheduled slot carrying that episode. Slot counts describe scheduled exposure. The data do not establish individual speaking time or an individual's political position. Published policy positions on the website belong to their respective organizations.

The measured opinion index uses separately approved assessments and attributable minutes under [METHODOLOGY.md](../METHODOLOGY.md). Neither an organization count nor a policy example enters that calculation on its own.

Sources: [ČRo Plus daily schedule, example](https://api.rozhlas.cz/data/v2/schedule/day/2026/11/27/plus.json) · [Interview Plus feed](https://api.mujrozhlas.cz/rss/podcast/1235fcbc-baa9-3656-9488-857fca2eb987.rss) · [Osobnost Plus feed](https://api.mujrozhlas.cz/rss/podcast/ad21758a-b517-328e-9bb0-2a2e2819f0b5.rss) · [Pro a proti feed](https://api.mujrozhlas.cz/rss/podcast/0bc5da25-f081-33b6-94a3-3181435cc0a0.rss).
