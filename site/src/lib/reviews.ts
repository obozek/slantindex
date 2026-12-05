import reviewed from "../../../data/research/reviewed-contributions.json";
import {data} from "./data";
import {mergeEditorialAssessments} from "./assessment-selection";
import {batchItems} from "./text-batches";

export const relevanceLabels = {
  awaiting: "Relevance neověřena",
  excluded: "Mimo rozsah osy",
  relevant: "Relevantní, bez použitelného skóre",
} as const;

const editorialObserved = data.mode === "observed" && Object.keys(data.records.entity).length === 0;
const editorialReviews = {
  assessments: [...reviewed.assessments, ...batchItems("assessments")],
  appearances: [...reviewed.appearances, ...(batchItems("reviewedAppearances") as Array<Record<string, unknown> & {edition:string}>).map(
    ({edition, ...appearance}) => ({...appearance, recording: edition}))],
} as unknown as typeof reviewed;
const rawAssessments = Object.fromEntries(editorialReviews.assessments
  .filter(review => review.decision === "approved" && review.publishable)
  .map(review => [review.id, review]));
const releaseReviews = data.researchWindow ?? data.textReviews;
const releaseDecisions = releaseReviews?.decisions ?? [];
const releasedEditions = new Set([...data.broadcasts, ...(data.textReviews?.unmatchedEditions ?? [])]
  .map(ep => (ep.creditSource ?? ep.source) + "\n" + ep.date));

export const publicAssessments = editorialObserved
  ? mergeEditorialAssessments(releaseReviews?.assessments, rawAssessments)
  : (releaseReviews?.assessments ?? {});

export const publicDecisions = editorialObserved
  ? [...releaseDecisions, ...editorialReviews.appearances.filter(
    decision => !releasedEditions.has(decision.source + "\n" + decision.date))]
  : releaseDecisions;
