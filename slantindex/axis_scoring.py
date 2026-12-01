"""Score previously credited contributions using the scope of each appearance."""
from fractions import Fraction

from . import analysis
from .editorial import AXES


def apply_exclusions(rows, records):
    for row in rows:
        appearance = records["episode"][row["episode"]]["appearances"][row["person"]]
        for axis in appearance.get("exclusions", {}):
            row["axes"][axis] = dict(subject=None, assessment=None, status="excluded", score=None)
    return rows


def measure(rows, axis, weighting="time"):
    eligible_rows = []
    excluded = Fraction()
    for row in rows:
        if row["axes"][axis]["status"] == "excluded":
            excluded += row["seconds"] if weighting == "time" else int(row["original"])
        else:
            eligible_rows.append(row)
    result = analysis.measure(eligible_rows, axis, weighting)
    eligible = result["total"]
    result.update(total=eligible + excluded, eligible=eligible, excluded=excluded)
    if excluded:
        result["missing"]["excluded"] = excluded
    # A subject-level 'inapplicable' assessment does not establish that the contribution was outside scope.
    if eligible and result["missing"].get("inapplicable"):
        bins = result["bins"]
        weighted = sum(value * count for value, count in bins.items())
        unresolved = eligible - sum(bins.values())
        result["sensitivity"] = [(weighted + bound * unresolved) / eligible for bound in (-2, 2)]
    return result


def public_measure(rows, axis, weighting, *, complete=True):
    result = measure(rows, axis, weighting)
    if not complete:
        result["reasons"].append("schedule")
    if result["reasons"]:
        result.update(index=None, sensitivity=None)
    return result


def summarize(rows, *, complete=True):
    result = analysis.summarize(rows, complete=complete)
    for axis in AXES:
        changed = any(row["axes"][axis]["status"] in ("excluded", "inapplicable") for row in rows)
        for weighting, reading in result["axes"][axis].items():
            if changed:
                result["axes"][axis][weighting] = public_measure(rows, axis, weighting, complete=complete)
            else:
                reading.update(eligible=reading["total"], excluded=0)
    return result
