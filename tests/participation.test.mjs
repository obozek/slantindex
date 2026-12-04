import assert from "node:assert/strict";
import test from "node:test";
import {countParticipation, participationPeriods} from "../site/src/lib/participation.ts";

test("counts distinct guests, editions and repeats in the Prague-date window", () => {
  const [period, longer] = participationPeriods("2026-12-03", "2025-07-08");
  assert.equal(period.first, "2026-11-04");
  assert.equal(longer.first, "2026-09-05");
  const edition = {
    institution: "alarm", guest: "a", edition: "edition", date: "2026-11-03",
    slots: [
      {id: "before", day: "2026-11-03", repeat: false},
      {id: "edge", day: "2026-11-04", repeat: true},
      {id: "last", day: "2026-12-03", repeat: true},
      {id: "after", day: "2026-12-04", repeat: true},
    ],
  };
  const textOnly = {...edition, guest: "b", date: "2026-11-24", edition: "text", slots: []};
  const rows = [
    edition, {...edition, guest: "b"}, edition, textOnly,
    {...textOnly, institution: "faculty"}, {...textOnly, guest: "outside", date: "2026-11-03"},
  ];
  assert.deepEqual(Object.fromEntries(countParticipation(rows, period)), {
    alarm: {guests: 2, editions: 2, repeats: 2},
    faculty: {guests: 1, editions: 1, repeats: 0},
  });
});
