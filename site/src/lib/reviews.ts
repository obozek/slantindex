import reviewed from "../../../data/research/reviewed-contributions.json";
import {data} from "./data";
import {batchItems} from "./text-batches";

const editorialObserved = data.mode === "observed" && Object.keys(data.records.entity).length === 0;
const editorialReviews = {
  assessments: [...reviewed.assessments, ...batchItems("assessments")],
  appearances: [...reviewed.appearances, ...(batchItems("reviewedAppearances") as Array<Record<string, unknown> & {edition:string}>).map(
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
