# RFC: public scored ledger for observed releases

Status: proposal. It needs an editorial and privacy decision before any code changes.

## Problem

The observed release publishes credited minutes per airing (`airtime[]`), but no score. The builder refuses any approved score in the audited aggregate (`slantindex/release.py:209`), and the verifier requires zero scored minutes (`scripts/verify_release.py:261`). The first approved assessment therefore stops the build instead of publishing a number. The 23 pending organization proposals already cover 1 336.5 economic minutes of 12 720.7 (10.5 %).

## Proposal

Add one public table to the observed release. Each row is one part of one airing's credited minutes on one axis.

| Field | Meaning |
|---|---|
| `slotId` | The scheduled airing, as in `airtime[].slotId` |
| `axis` | `economic` or `cultural` |
| `minutes` | Credited minutes of this part, after the split between guests |
| `subject` | Public ID of the scored organization or party, or null |
| `assessment` | Public ID of the approved assessment, or null |
| `status` | `scored`, `disputed`, `insufficient`, `inapplicable`, `awaiting` or `unclassified` |
| `score` | −2 to +2 when `status` is `scored`, else null |

Rules:

1. A row never names a person. A guest who represents an organization or a party contributes through that subject. A guest who speaks personally contributes an `unclassified` row. Personal scores stay out of this table until a separate privacy decision allows them (`PRIVACY.md`, "Editorial decisions and the release boundary").
2. For each airing and axis, the rows sum to `airtime[].minutes` of that airing.
3. The station index for an axis is `Σ score × minutes / Σ minutes` over the `scored` rows. Coverage is the scored minutes divided by all minutes. The thresholds in `METHODOLOGY.md` decide publication, unchanged.
4. Several guests of one organization in one airing produce one row. This avoids a row count that reveals the number of people.

## Worked example

| Airing | Credited | Guests | Rows on the economic axis |
|---|---:|---|---|
| A | 30 min | one guest for institution X (+1) | 30 min, X, scored +1 |
| B | 40 min | one guest for X, one for Y (not reviewed) | 20 min, X, scored +1; 20 min, Y, awaiting |
| C | 30 min | one independent guest | 30 min, null, unclassified |

Index: (30 × 1 + 20 × 1) / 50 = +1. Coverage: 50 / 100 = 50 %. The index stays withheld because coverage is below 60 %.

## What changes after approval

- `slantindex/research_window.py` writes the rows from the private database.
- `slantindex/release.py:209` accepts scored rows when their evidence is public in `records.assessment` or `positionSources`.
- `scripts/verify_release.py` recomputes the index, coverage and thresholds from the rows with its own code and checks rule 2 against `airtime[]`.
- `/minuty/` shows the rows of each airing next to its recording.

## Decisions needed

1. Is it acceptable to publish minutes and a score per airing for a named organization or party? `broadcasts[].organizations` already links organizations to recordings.
2. Is rule 4 enough to protect a single guest of a small organization, or does an organization need a minimum number of airings before its rows appear?
3. Should `unclassified` minutes count in the coverage denominator? This RFC counts them, as `METHODOLOGY.md` counts all credited minutes.
