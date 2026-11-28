# ČRo Plus schedule pilot

Observed on 28 November 2026. Both samples cover Monday through Sunday. Every day returned a nonempty JSON schedule for Plus with timestamps on the requested Prague date.

| Week | Days returned | Schedule entries | Marked repeats | Entries without a show ID | Scheduled minutes recovered | Share of week |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2–8 December 2024 | 7/7 | 612 | 179 | 157 | 9,747.23 | 96.7% |
| 16–22 November 2026 | 7/7 | 601 | 184 | 140 | 9,928.00 | 98.5% |

The denominator is 10,080 elapsed minutes per sampled week. Each numerator is the union of scheduled intervals clipped to the local day. The uncovered 332.77 and 152 minutes describe gaps in the published schedule. They could include junctions, short bulletins or rounding. Actual time off air cannot be inferred.

On 22 November 2026 the 09:00 bulletin runs until 09:07 and the following item begins at 09:05. Adding their durations would count two minutes twice. Several “Zprávy v půl” bulletins have an empty edition array. They remain valid slots. A schedule ID identifies an individual transmission. Its edition link identifies a show. Neither identifies a specific archive episode. [Inspect the source day](https://api.rozhlas.cz/data/v2/schedule/day/2026/11/22/plus.json).

## Reproduce

Run the import and export commands in the README for each date range. For each export, sum `slots`, `repeatSlots`, `missingShowId` and `coveredSeconds`; divide the last sum by 60 for minutes. Upstream schedules may be revised. [Earlier sample, first day](https://api.rozhlas.cz/data/v2/schedule/day/2024/12/02/plus.json) · [Recent sample, first day](https://api.rozhlas.cz/data/v2/schedule/day/2026/11/16/plus.json)

## Recording and timing checks

The following comparison checked every scheduled item starting in both weeks. A confirmed match requires a reviewed recording with the same station transmission ID and identical start and end times. Unmatched slots can have recordings elsewhere in the archive. Overlaps count starts before a preceding interval ended. News bulletins often lack an edition identifier.

| Week | Genre code | Slots | Reviewed recording matches | Missing show ID | Overlapping starts |
| --- | --- | ---: | ---: | ---: | ---: |
| December 2024 | PDF | 7 | 0 | 4 | 0 |
| December 2024 | PRO | 8 | 0 | 0 | 0 |
| December 2024 | PUB | 276 | 0 | 11 | 0 |
| December 2024 | ZOS | 8 | 0 | 8 | 8 |
| December 2024 | ZPR | 313 | 0 | 134 | 20 |
| November 2026 | PRO | 7 | 0 | 0 | 0 |
| November 2026 | PUB | 290 | 52 | 11 | 9 |
| November 2026 | ZPR | 304 | 0 | 129 | 16 |

This pilot used the then-reviewed recording ledger. It found no conflicting start or end among its 52 links. It cannot estimate an identity error rate for unreviewed people or missing recordings. The per-show results retain 44 and 49 genre/show groups including unknown identifiers. Run `python3 -m slantindex.pilot` to compare the current ledger against both live weeks. Differences after new editorial matches are expected. [Pilot by show](pilot-by-show.json) · [Original verification run](https://github.com/obozek/slantindex/actions/runs/46196073157)

The sweetened-drinks debate identifies two speakers and refers to an October 2024 premiere. A later article date supplies neither a new premiere nor the start time or duration of a repeat. The 25 November 2026 Radiožurnál interview has one named interviewee and three article credits. The Plus schedule had zero entries with that show's title on that date. There is no confirmed Plus appearance from that article. [Two-guest debate](https://plus.rozhlas.cz/dan-ze-slazenych-napoju-snizi-obezitu-soudi-ekonom-napoje-za-nemuzou-mini-9324188) · [Radiožurnál interview](https://radiozurnal.rozhlas.cz/danime-praci-ale-majetek-temer-vubec-cesko-je-v-tom-vyjimecne-rika-sociolog-9658893) · [Plus schedule](https://api.rozhlas.cz/data/v2/schedule/day/2026/11/25/plus.json)

## Backfill after the pilot

The monthly backfill retained all 788 requested dates from 1 September 2024 through 28 October 2026. Together with the 30-day November baseline, the archive has 818 consecutive source days and 70,005 scheduled starts through 27 November 2026. An additional request recovered 31 August 2024 (87 scheduled starts). With this lead-in the archive has 819 consecutive days and 70,092 starts. The first plotted endpoint, 28 November 2024, has all 90 days. [Lead-in verification](https://github.com/obozek/slantindex/actions/runs/46197821623) Schedule recovery proves neither continuous coverage within a day nor verified participants. Each versioned row links the exact source day. [Backfill run](https://github.com/obozek/slantindex/actions/runs/46195488904) · [Monthly data](../data/archive/)
