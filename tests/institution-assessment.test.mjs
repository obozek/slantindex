import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import test from "node:test";
import {
  assessmentAt, assessmentOwnedBy, assessmentOwnership, currentEditorialAssessments,
  latestReviewedAssessmentDate, mergeEditorialAssessments,
} from "../site/src/lib/assessment-selection.ts";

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

test("profile date includes a completed review published after the newest broadcast", () => {
  assert.equal(latestReviewedAssessmentDate("2026-12-07", [
    {reviewedAt: "2026-12-09"},
    {reviewedAt: "2026-12-10"},
    {},
  ]), "2026-12-10");
});

test("profile date never moves backwards behind the newest broadcast", () => {
  assert.equal(latestReviewedAssessmentDate("2026-12-07", [
    {reviewedAt: "2026-12-05"},
  ]), "2026-12-07");
});

test("Alarm cards resolve both approved +2 assessments from editorial data", () => {
  const batch = JSON.parse(readFileSync(
    new URL("../data/research/text-batches/2026-11-24.json", import.meta.url), "utf8",
  ));
  const editorial = Object.entries(currentEditorialAssessments(batch.assessments));
  for (const axis of ["economic", "cultural"]) {
    const current = assessmentAt(editorial, "alarm", axis, "2026-12-03");
    assert.equal(current?.[1].decision, "approved");
    assert.equal(current?.[1].publishable, true);
    assert.equal(current?.[1].score, 2);
    assert.deepEqual(current[1].corrections.map(({from, to}) => [from.score, to.score]), [[null, 1], [1, 2]]);
    assert.equal(current[1].corrections.at(-1).to.since, current[1].since);
  }
});

test("guest previews distinguish an institution score from a personal score", () => {
  assert.deepEqual(
    assessmentOwnership(
      {subject: "hudebni-festival-znojmo", organization: "hudebni-festival-znojmo"},
      {id: "jiri-ludvik", name: "Jiří Ludvík"},
      "Hudební festival Znojmo",
    ),
    {
      owner: "zastoupené instituce Hudební festival Znojmo",
      scoreLabel: "Skóre instituce",
    },
  );
  assert.deepEqual(
    assessmentOwnership({subject: "apolena-rychlikova", organization: null},
      {id: "apolena-rychlikova", name: "Apolena Rychlíková"}),
    {owner: "osoby Apolena Rychlíková", scoreLabel: "Osobní skóre"},
  );
  assert.deepEqual(
    assessmentOwnership({subject: "jana-murova", organization: "ANO"},
      {id: "jana-murova", name: "Jana Murová"}),
    {owner: "osoby Jana Murová", scoreLabel: "Osobní skóre"},
  );
});

test("institution previews resolve assessments whose subject is its representative", () => {
  const owned = [["festival-cultural", {
    subject: "jiri-ludvik", organization: "hudebni-festival-znojmo",
    axis: "cultural", score: 1, since: "2026-11-27", until: null,
  }]];
  const current = assessmentOwnedBy(
    owned, "hudebni-festival-znojmo", "cultural", "2026-12-03",
  );
  assert.equal(current?.[0], "festival-cultural");
  assert.equal(current?.[1].score, 1);
});
