export type DatedAssessment = {
  subject: string;
  organization?: string | null;
  axis: string;
  since: string;
  until: string | null;
};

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
