import assert from "node:assert/strict";
import test from "node:test";
import {assessmentAt, mergeEditorialAssessments} from "../site/src/lib/assessment-selection.ts";

const assessments = [
  ["organizace-pro-pomoc-uprchlikum-cultural-2026-08", {
    subject: "organizace-pro-pomoc-uprchlikum", axis: "cultural", score: 0,
    since: "2026-08-13", until: "2026-12-02",
  }],
  ["organizace-pro-pomoc-uprchlikum-cultural-2026-12", {
    subject: "organizace-pro-pomoc-uprchlikum", axis: "cultural", score: 1,
    since: "2026-12-02", until: null,
  }],
];

test("profile cards select the revision valid on the newest catalogued day", () => {
  const current = assessmentAt(
    assessments, "organizace-pro-pomoc-uprchlikum", "cultural", "2026-12-03",
  );
  assert.equal(current?.[0], "organizace-pro-pomoc-uprchlikum-cultural-2026-12");
  assert.equal(current?.[1].score, 1);
});

test("dated lookup preserves the previous OPU score", () => {
  const historical = assessmentAt(
    assessments, "organizace-pro-pomoc-uprchlikum", "cultural", "2026-11-27",
  );
  assert.equal(historical?.[0], "organizace-pro-pomoc-uprchlikum-cultural-2026-08");
  assert.equal(historical?.[1].score, 0);
});

test("editorial interval correction overrides the rolling release snapshot", () => {
  const release = {old: {until: null, score: 0}};
  const editorial = {old: {until: "2026-12-02", score: 0}, current: {until: null, score: 1}};
  assert.deepEqual(mergeEditorialAssessments(release, editorial), editorial);
});
