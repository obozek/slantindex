# November airtime and score coverage

The observed research window runs from 29 October to 27 November 2026 in Prague. The technical SQLite schedule contains 2,594 entries across all 30 days. The reviewed interview collection matches 136 recordings to 358 scheduled broadcasts across seven programmes. External guest and commentary roles account for 133 interviews, 352 broadcasts, 152 distinct guests and 8,960 estimated minutes. The other six broadcasts feature ČRo staff and are excluded from the external-role denominator. The archive's three-show episode browser remains available separately.

The durations use planned slots for complete interviews. An interview with two external guests assigns half the slot to each. At 09:34 on 20 November, a 26-minute Pro a proti debate therefore credits 13 estimated minutes to each of the two guests. A repeat can add time without adding a premiere. The corpus omits unmatched appearances and magazine segments of unknown length. For example, the 133 schedule entries for Názory a argumenty include entire blocks whose programme description often identifies only the presenter. Assigning the full block to every commentator would multiply the same minutes.

## Score availability

| External guest airtime in the seven reviewed shows | Economic | Cultural |
| --- | ---: | ---: |
| Minutes with approved assessments | 0 | 0 |
| Minutes covered if all current institutional proposals were approved | 1,030 | 1,151 |
| Distinct guests with proposed scores | 19 | 20 |
| Guest–episode appearances in confirmed premieres with proposed scores | 21 | 22 |
| Conditional coverage | 11.5% | 12.8% |
| Additional minutes needed to reach 60% after those approvals | 4,346 | 4,225 |

The 60% threshold is 5,376 minutes per axis for this sample. Documented organizations currently account for 4,364 minutes. Even scoring every such organization would cover 48.7%. The remaining 4,596 minutes have no assigned organization. An additional 1,012 of those minutes would need newly verified representation or personal evidence even in that best case. A party programme, an academic's publication, and a statement made by the guest on their own behalf establish different things. The data retain unknown positions on each axis independently.

[Research on the most frequent organizations](november-organization-research.md) · [358 broadcast times, credited external minutes and ČRo source links](../data/research/airtime/2026-11-27.csv) · [Window totals by programme and organization](../data/research/windows/2026-11-27.json) · [Dated institutional proposals and exact evidence](../data/research/organization-proposals.json) · [Rules for publication](../METHODOLOGY.md)

## Reproduce the calculation

Use the observed research SQLite database supplied with the review. The repository versions the aggregate research record and the organizational evidence. The working database contains the professional appearance records, broadcast times and source links. The following command reads it without changing decisions or exporting named records.

```sh
python3 -m slantindex.research_window --db SlantIndex-2026-11-27.sqlite --to 2026-11-27
```

Add `--format airings` to reproduce the per-broadcast CSV.

The calculation resolves evidence at the episode date, allocates overlaps before filtering and includes unscored minutes in its denominator. It computes an additional coverage scenario for pending organizational assessments. The scenario cannot approve reviews or populate the station gauges. The observed site shows the matching window's coverage when its archive totals agree with the reviewed snapshot. Other windows and demo builds use their own data.
