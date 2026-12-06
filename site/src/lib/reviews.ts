import reviewed from "../../../data/research/reviewed-contributions.json";
import {data, type ReviewedContribution} from "./data";
import {currentEditorialAssessments, mergeEditorialAssessments, type EditorialAssessment} from "./assessment-selection";
import {batchItems} from "./text-batches";

export const relevanceLabels = {
  awaiting: "Relevance neověřena",
  excluded: "Mimo rozsah osy",
  relevant: "Relevantní, bez použitelného skóre",
} as const;

type EditorialAppearance = Omit<ReviewedContribution, "slots" | "corrections"> & {
  revision: number; reviewedAt: string; origin: string; ruleVersion: string;
  previousRevision?: number; correctionReason?: string; correctionSource?: string;
};

function currentEditorialAppearances(appearances: EditorialAppearance[]) {
  const current = new Map<string, ReviewedContribution>();
  for (const {previousRevision, correctionReason, correctionSource, ...claim} of appearances) {
    const key = JSON.stringify([claim.recording, claim.date, claim.person, claim.axis]);
    const previous = current.get(key);
    if (previous?.revision !== undefined && previous.revision >= claim.revision) continue;
    const corrections = previous && previousRevision && correctionReason ? [...(previous.corrections ?? []), {
      fromRevision: previousRevision, toRevision: claim.revision,
      fromStatus: previous.status, toStatus: claim.status,
      fromAssessment: previous.assessment ?? null, toAssessment: claim.assessment ?? null,
      date: claim.reviewedAt, origin: claim.origin, ruleVersion: claim.ruleVersion,
      reason: correctionReason, source: correctionSource ?? claim.scopeSource ?? claim.source,
    }] : undefined;
    current.set(key, {...claim, slots: [], ...(corrections && {corrections})});
  }
  return [...current.values()];
}

const editorialObserved = data.mode === "observed" && Object.keys(data.records.entity).length === 0;
const editorialReviews = {
  assessments: [...reviewed.assessments, ...batchItems("assessments")],
  appearances: [...reviewed.appearances, ...(batchItems("reviewedAppearances") as Array<Record<string, unknown> & {edition:string}>).map(
    ({edition, ...appearance}) => ({...appearance, recording: edition}))],
} as unknown as typeof reviewed;
const rawAssessments = currentEditorialAssessments(
  editorialReviews.assessments as Array<(typeof reviewed.assessments)[number] & EditorialAssessment>,
);
const releaseReviews = data.researchWindow ?? data.textReviews;
const releaseDecisions = releaseReviews?.decisions ?? [];
const releasedEditions = new Set([...data.broadcasts, ...(data.textReviews?.unmatchedEditions ?? [])]
  .map(ep => (ep.creditSource ?? ep.source) + "\n" + ep.date));

export const publicAssessments = editorialObserved
  ? mergeEditorialAssessments(releaseReviews?.assessments, rawAssessments)
  : (releaseReviews?.assessments ?? {});

export const publicDecisions = editorialObserved
  ? [...releaseDecisions, ...currentEditorialAppearances(editorialReviews.appearances as EditorialAppearance[]).filter(
    decision => !releasedEditions.has(decision.source + "\n" + decision.date))]
  : releaseDecisions;

type PublicDecision = (typeof publicDecisions)[number];
type AppearanceEvidence = {date: string; url: string; archiveUrl?: string};

const appearanceKey = (person: string, date: string) => JSON.stringify([person, date]);
const decisionsByPersonDate = Map.groupBy(publicDecisions, row => appearanceKey(row.person, row.date));

export function decisionMatchesAppearance(decision: PublicDecision, appearance: AppearanceEvidence) {
  return decision.date === appearance.date && (
    decision.recording === appearance.archiveUrl || decision.source === appearance.url || decision.scopeSource === appearance.url
  );
}

export function appearanceDecisions(person: string, appearance: AppearanceEvidence) {
  return (decisionsByPersonDate.get(appearanceKey(person, appearance.date)) ?? [])
    .filter(row => decisionMatchesAppearance(row, appearance));
}
