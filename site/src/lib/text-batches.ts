type TextBatch = {
  guestProfiles?: unknown[];
  guestProfilePatches?: unknown[];
  institutions?: unknown[];
  affiliations?: unknown[];
  assessments?: unknown[];
  reviewedAppearances?: unknown[];
  credits?: Record<string, unknown>;
  images?: Record<string, unknown>;
};

const modules = import.meta.glob("../../../data/research/text-batches/*.json", {
  eager: true,
  import: "default",
});

// Lexicographic file order is chronological for YYYY-MM-DD batch names. It also
// makes later profile patches deterministic when one person appears repeatedly.
export const textBatches = Object.entries(modules)
  .sort(([left], [right]) => left.localeCompare(right))
  .map(([, value]) => value as TextBatch);

export function batchItems(key: "guestProfiles" | "guestProfilePatches" | "institutions" |
  "affiliations" | "assessments" | "reviewedAppearances") {
  return textBatches.flatMap(batch => batch[key] ?? []);
}

export function batchRecords(key: "credits" | "images") {
  return Object.assign({}, ...textBatches.map(batch => batch[key] ?? {}));
}
