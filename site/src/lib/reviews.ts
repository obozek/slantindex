import reviewed from "../../../data/research/reviewed-contributions.json";
import {data} from "./data";

const editorialObserved = data.mode === "observed" && Object.keys(data.records.entity).length === 0;
const rawAssessments = Object.fromEntries(reviewed.assessments
  .filter(review => review.decision === "approved" && review.publishable)
  .map(review => [review.id, review]));

export const publicAssessments = editorialObserved
  ? {...rawAssessments, ...data.researchWindow?.assessments}
  : (data.researchWindow?.assessments ?? {});

export const publicDecisions = editorialObserved
  ? reviewed.appearances
  : (data.researchWindow?.decisions ?? []);
