import {data, entityUrl} from "./data";
import type {Axis, Credit} from "./data";
import {assessmentOwnedBy} from "./assessment-selection";
import {publicAssessments} from "./reviews";

// Editorial profiles can include completed days stored outside the rolling
// research window.  Use the newest catalogued Prague day for profile cards;
// data.last alone would leave a newer, already published revision invisible.
export const profileAssessmentDate = Object.keys(data.additionalSchedules ?? {}).reduce(
  (latest, date) => date > latest ? date : latest,
  data.last,
);

export function institutionAssessment(id: string, axis: Axis, asOf = profileAssessmentDate) {
  return assessmentOwnedBy(
    Object.entries({...publicAssessments, ...data.records.assessment}), id, axis, asOf,
  );
}

export function institutionRows(credits: Credit[], catalogueCounts?: Map<string, number>) {
  const airings = new Map<string, Set<string>>();
  for (const credit of credits) {
    const org = data.records.episode[credit.episode].appearances[credit.person].represents;
    if (!org) continue;
    const ids = airings.get(org) ?? new Set<string>();
    ids.add(credit.airing);
    airings.set(org, ids);
  }
  const profiles = new Map(data.institutions.map(profile => [profile.id, profile]));
  const ids = new Set([...profiles.keys(), ...airings.keys(), ...Object.keys(data.records.entity)
    .filter(id => data.records.entity[id].type !== "person")]);
  return Array.from(ids, id => {
    const name = data.records.entity[id]?.name ?? profiles.get(id)!.name;
    return {
      id, name, href: data.records.entity[id] ? entityUrl(id) : "/instituce/" + id + "/",
      count: catalogueCounts ? (catalogueCounts.get(name) ?? 0) : (airings.get(id)?.size ?? 0),
    };
  }).sort((a,b) => b.count-a.count || a.name.localeCompare(b.name,"cs"));
}
