# Reading a published SlantIndex snapshot

Start with `/summary.json`. All routes below are static files on the same host as the dashboard. Check `mode` and the inclusive Prague dates before citing any figure. A demo is synthetic. A staging period can differ from the live period.

| Field in summary version 1 | Meaning |
| --- | --- |
| `axes.economic`, `axes.cultural` | Station overview for external voices, weighted by time. `index` is a number from −2 to +2 or null. `coverage` is a fraction from 0 to 1 or null when there is no denominator. `reasons` lists failed publication conditions. |
| `schedule` | Days with a recovered schedule and the number of scheduled entries in the period. |
| `matched` | Distinct public recording matches and their scheduled airings, including repeats. |
| `auditedSample` | Curated observed window with attributable external participants. Guest and recording counts are distinct within the window. Estimated minutes can include interviewer questions. Null means this build has no matching aggregate audit. |

The homepage and the summary read the same release. To trace one recording in an observed build, use the published snapshot and preserve both source URLs. Replace the host with the deployment under review.

```sh
curl -fsS "$SITE/summary.json" | jq '{mode, period, axes, matched, auditedSample}'
curl -fsS "$SITE/data.json" | jq '.broadcasts[] | select(.show == "Interview Plus") | {topic, recording: .source, airings: [.slots[] | {start, end, repeat, schedule: .source}]}'
```

An organization's appearance count measures appearances in a documented capacity. A policy citation alone supplies no airtime. Pending proposals never fill a missing index. See [methodology](../METHODOLOGY.md) for the threshold and [testing](../TESTING.md) for builds from local inputs.
