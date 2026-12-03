import reviewed from "../../../data/research/reviewed-contributions.json";
import augustEighteenth from "../../../data/research/text-batches/2026-08-18.json";
import {data} from "./data";

const editorialObserved = data.mode === "observed" && Object.keys(data.records.entity).length === 0;
const editorialReviews = {
  assessments: [...reviewed.assessments, ...augustEighteenth.assessments],
  appearances: [...reviewed.appearances, ...augustEighteenth.reviewedAppearances.map(
    ({edition, ...appearance}) => ({...appearance, recording: edition}))],
} as unknown as typeof reviewed;
const rawAssessments = Object.fromEntries(editorialReviews.assessments
  .filter(review => review.decision === "approved" && review.publishable)
  .map(review => [review.id, review]));

export const publicAssessments = editorialObserved
  ? {...rawAssessments, ...data.researchWindow?.assessments}
  : (data.researchWindow?.assessments ?? {});

export const publicDecisions = editorialObserved
  ? editorialReviews.appearances
  : (data.researchWindow?.decisions ?? []);
