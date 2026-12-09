export type DatedAssessment = {
  subject: string;
  organization?: string | null;
  axis: string;
  since: string;
  until: string | null;
};

type AssessmentSnapshot = Pick<DatedAssessment, "since" | "until"> & {
  revision: number;
  status: "scored" | "insufficient" | "disputed";
  score: number | null;
};

export type AssessmentCorrection = {
  from: AssessmentSnapshot;
  to: AssessmentSnapshot;
  date: string;
  origin: string;
  model: string;
  ruleVersion: string;
  reason: string;
  source: string;
};

export type EditorialAssessment = AssessmentSnapshot & DatedAssessment & {
  id: string;
  decision: string;
  publishable: boolean;
  reviewedAt: string;
  origin: string;
  model: string;
  ruleVersion: string;
  previousRevision?: number;
  correctionReason?: string;
  correctionSource?: string;
};

function snapshot({revision, status, score, since, until}: AssessmentSnapshot): AssessmentSnapshot {
  return {revision, status, score, since, until};
}

export function currentEditorialAssessments<T extends EditorialAssessment>(records: T[]) {
  type Current = Omit<T, "previousRevision" | "correctionReason" | "correctionSource"> & {
    corrections?: AssessmentCorrection[];
  };
  const current: Record<string, Current> = {};
  // The release builder validates the same batches before Astro builds.
  for (const {previousRevision, correctionReason, correctionSource, ...review} of records) {
    if (review.decision !== "approved" || !review.publishable) continue;
    const previous = current[review.id];
    if (previous && previous.revision >= review.revision) continue;
    const corrections = previous && previous.revision === previousRevision && correctionReason && correctionSource
      ? [...(previous.corrections ?? []), {
          from: snapshot(previous), to: snapshot(review), date: review.reviewedAt,
          origin: review.origin, model: review.model, ruleVersion: review.ruleVersion,
          reason: correctionReason, source: correctionSource,
        }]
      : undefined;
    current[review.id] = {...review, ...(corrections && {corrections})};
  }
  return current;
}

export function assessmentOwnership(
  review: Pick<DatedAssessment, "subject" | "organization">,
  person: {id: string; name: string},
  institutionName?: string,
) {
  return review.organization && review.subject !== person.id
    ? {
        owner: `zastoupené instituce ${institutionName ?? review.organization}`,
        scoreLabel: "Skóre instituce",
      }
    : {owner: `osoby ${person.name}`, scoreLabel: "Osobní skóre"};
}

export function mergeEditorialAssessments<T>(
  release: Record<string, T> | undefined, editorial: Record<string, T>,
) {
  // The rolling release is an older snapshot. A dated editorial correction
  // with the same id must win so its revised interval reaches public cards.
  return {...(release ?? {}), ...editorial};
}

export function latestReviewedAssessmentDate<T extends {reviewedAt?: string}>(
  fallback: string, assessments: T[],
) {
  return assessments.reduce(
    (latest, assessment) => assessment.reviewedAt && assessment.reviewedAt > latest
      ? assessment.reviewedAt
      : latest,
    fallback,
  );
}

export function assessmentAt<T extends DatedAssessment>(
  assessments: [string, T][], subject: string, axis: string, asOf: string,
) {
  return assessments.find(([, review]) =>
    review.subject === subject && review.axis === axis &&
    review.since <= asOf && (!review.until || asOf < review.until)
  );
}

export function assessmentOwnedBy<T extends DatedAssessment>(
  assessments: [string, T][], owner: string, axis: string, asOf: string,
) {
  return assessments.find(([, review]) =>
    (review.subject === owner || review.organization === owner) && review.axis === axis &&
    review.since <= asOf && (!review.until || asOf < review.until)
  );
}
