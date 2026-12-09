import {data, entityUrl} from "./data";
import type {Axis, Credit} from "./data";
import {assessmentOwnedBy, latestReviewedAssessmentDate} from "./assessment-selection";
import {publicAssessments} from "./reviews";

// Editorial profiles can include completed days stored outside the rolling
// research window, and a profile review can be published after the newest
// broadcast day.  Use the newest published review date for profile cards too;
// data.last alone would leave that completed review labelled as awaiting.
const latestCataloguedDate = Object.keys(data.additionalSchedules ?? {}).reduce(
  (latest, date) => date > latest ? date : latest,
  data.last,
);
export const profileAssessmentDate = latestReviewedAssessmentDate(
  latestCataloguedDate,
  Object.values(publicAssessments),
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
