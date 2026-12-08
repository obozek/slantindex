import affiliationFacts from "../../../data/research/guest-affiliations.json";
import pictures from "../../../data/research/profile-images.json";
import guestProfiles from "../../../data/research/public-guest-profiles.json";
import institutionProfiles from "../../../data/research/institutions.json";
import {data} from "./data";
import {dayPackets, pragueDay} from "./days";
import {anchor, organizations} from "./broadcasts";
import {decisionMatchesAppearance} from "./reviews";
import {batchItems, batchRecords} from "./text-batches";

type ProfilePatch = {id:string; description?:string; appearances?:unknown[]};
const profilePatches = Map.groupBy(batchItems("guestProfilePatches") as ProfilePatch[], patch => patch.id);
const editorialGuestProfiles = ([...guestProfiles, ...batchItems("guestProfiles")] as typeof guestProfiles)
  .map(guest => {
    const patches = profilePatches.get(guest.id) ?? [];
    return patches.reduce((profile, patch) => ({...profile,
      description: patch.description ?? profile.description,
      appearances: [...profile.appearances, ...(patch.appearances ?? [])],
    }), guest as unknown as {description:string; appearances:unknown[]});
  }) as unknown as typeof guestProfiles;
const editorialInstitutionProfiles = [
  ...institutionProfiles,
  ...batchItems("institutions"),
] as unknown as typeof institutionProfiles;
const editorialAffiliationFacts = [
  ...affiliationFacts,
  ...batchItems("affiliations"),
] as unknown as typeof affiliationFacts;

export const photos: Record<string, {source:string; credit:string; license:string; alt?:string; image?:string; original?:boolean; retrievalSource?:string}> = {...pictures, ...batchRecords("images")};
type Appearance = (typeof editorialGuestProfiles)[number]["appearances"][number] & {
  relatedSource?: {url: string; label: string; note: string};
  stationContributor?: boolean;
};

export function appearanceAnchor(appearance: Pick<Appearance, "date" | "show" | "url">) {
  return "vystoupeni-" + appearance.date + "-" + anchor(appearance.show) + "-" + appearance.url;
}

export function appearanceHref(guestId: string, appearance: Pick<Appearance, "date" | "show" | "url">) {
  return "/hoste/" + guestId + "/#" + encodeURIComponent(appearanceAnchor(appearance));
}

export function unmatchedAppearanceAnchor(guestId: string, appearance: Pick<Appearance, "date" | "show" | "url">) {
  return "bez-casu-" + guestId + "-" + appearanceAnchor(appearance);
}

const airings = dayPackets.flatMap(day => day.airings);
const byRecording = Map.groupBy(airings, airing => airing.recording);
const programmeByDate = new Map(dayPackets.map(day => [day.date, new Map(day.entries?.map(entry => [entry.id, entry]))]));
const unmatchedBySource = new Map((data.textReviews?.unmatchedEditions ?? []).map(edition =>
  [edition.date + "\n" + edition.creditSource, edition.programmeCandidates]));

function appearanceCandidates(appearance: Appearance) {
  const programme = programmeByDate.get(appearance.date);
  return (unmatchedBySource.get(appearance.date + "\n" + appearance.url) ?? []).flatMap(candidate => {
    const entry = programme?.get(candidate.id);
    return entry ? [{...candidate, start: entry.start}] : [];
  });
}

function appearanceSlots(appearance: Appearance) {
  const matchesSource = (row: {show: string; creditSource?: string | null}, source: string) =>
    row.show === appearance.show && (row.creditSource === appearance.url || source === appearance.url || source === appearance.archiveUrl);
  if (appearance.exactSlotUnknown) return [];
  const episode = data.broadcasts.find(ep => ep.date === appearance.date && matchesSource(ep, ep.source));
  // A separately archived day has the matched transmission but no episode table.
  const first = airings.find(slot => !slot.repeat && pragueDay(slot.start) === appearance.date &&
    matchesSource(slot, slot.recording));
  // Plus may carry only a repeat of an edition first broadcast on another station.
  const archive = appearance.archiveUrl ?? appearance.url;
  const datedRepeat = byRecording.get(archive)?.find(slot =>
    slot.repeat && slot.show === appearance.show && pragueDay(slot.start) === appearance.date);
  const recording = episode?.source ?? first?.recording ?? datedRepeat?.recording;
  return (byRecording.get(recording ?? "") ?? []).filter(slot => slot.show === appearance.show)
    .sort((a, b) => Date.parse(a.start) - Date.parse(b.start));
}

// A compiled interview can contain parts from different schedule blocks.
export function excerptBlocks(clip: (typeof data.excerpts)[number]) {
  const starts = new Map<number, string>();
  for (const segment of clip.segments) {
    const block = segment.aircheck ?? clip;
    starts.set(block.slotId, block.start);
  }
  return Array.from(starts, ([id, start]) => ({id, start}))
    .sort((a, b) => Date.parse(a.start) - Date.parse(b.start));
}

function guestExcerptBlock(clip: (typeof data.excerpts)[number], reviewedId?: number) {
  const blocks = excerptBlocks(clip);
  if (reviewedId === undefined) return blocks.length === 1 ? blocks[0] : undefined;
  const block = blocks.find(block => block.id === reviewedId);
  if (!block) throw new Error("Guest block absent from excerpt: " + clip.source);
  return block;
}

const excerptBySource = new Map(data.excerpts.map(clip => [clip.source, clip]));
const namedRelease = Object.keys(data.records.entity).length > 0;
export const guests = data.mode === "observed" && !namedRelease
  ? editorialGuestProfiles.map(guest => ({...guest, appearances: guest.appearances
      .map((appearance: Appearance) => {
        const clip = excerptBySource.get(appearance.url);
        const excerpt = clip?.show === appearance.show && clip.date === appearance.date ? clip : undefined;
        const excerptBlock = excerpt && guestExcerptBlock(excerpt, appearance.excerptSlotId);
        return {...appearance, slots: appearanceSlots(appearance), programmeCandidates: appearanceCandidates(appearance), excerpt, excerptBlock};
      }).sort((a, b) => b.date.localeCompare(a.date))
    }))
  : [];

const guestsByName = Map.groupBy(guests, guest => guest.name);

export function appearanceHrefForDecision(decision: Parameters<typeof decisionMatchesAppearance>[0]) {
  const matches = (guestsByName.get(decision.person) ?? []).flatMap(guest =>
    guest.appearances.filter(appearance => decisionMatchesAppearance(decision, appearance))
      .map(appearance => appearanceHref(guest.id, appearance)));
  if (matches.length === 1) return matches[0];
}

export const guestsByExcerpt = Map.groupBy(
  guests.flatMap(guest => guest.appearances.filter(a => a.excerpt && !a.stationContributor)
    .map(a => ({source: a.url, guest, blockId: a.excerptBlock?.id}))),
  row => row.source
);

const publicInstitutionProfiles = data.mode === "observed" && !namedRelease
  ? editorialInstitutionProfiles
  : data.institutions;
const curated = new Map(publicInstitutionProfiles.map(profile => [profile.name, profile]));
const broadcasts = new Map(organizations.map(org => [org.name, org]));
const namedInstitutions = new Map(Object.values(data.records.entity)
  .filter(entity => entity.type !== "person").map(entity => [entity.name, entity.id]));
const names = new Set([...curated.keys(), ...broadcasts.keys()]);
export const institutions = Array.from(names, name => {
  const profile = curated.get(name);
  return {id:namedInstitutions.get(name) ?? profile?.id ?? anchor(name), name, profile, broadcasts:broadcasts.get(name)};
}).sort((a,b) => a.name.localeCompare(b.name, "cs"));
if (new Set(institutions.map(item => item.id)).size !== institutions.length) {
  throw new Error("Two institutions share a profile URL");
}
export const institutionByName = new Map(institutions.map(item => [item.name, item]));

const institutionById = new Map(institutions.map(item => [item.id, item]));
type Affiliation = {
  institution: (typeof institutions)[number];
  role: string;
  source: string;
  label: string;
  date: string;
  fromAppearance: boolean;
  workplace?: string;
};

function affiliationsFor(guest: (typeof guests)[number]) {
  const links: Affiliation[] = [];
  function add(id: string, detail: Omit<Affiliation, "institution">) {
    const institution = institutionById.get(id);
    if (!institution) throw new Error("Missing institution profile: " + id);
    links.push({institution, ...detail});
  }
  for (const fact of editorialAffiliationFacts.filter(row => row.guest === guest.id)) {
    add(fact.institution, {role: fact.role, date: fact.checked, source: fact.source,
      label: fact.label, fromAppearance: false});
  }
  for (const a of [...guest.appearances].sort((a, b) => b.date.localeCompare(a.date))) {
    const evidence = {source: a.url, label: a.show, date: a.date, fromAppearance: true};
    if (a.institution) {
      const role = a.affiliationRole ?? (a.workplace ? "Pracoviště" : "Zastoupení ve vysílání");
      add(a.institution, {...evidence, role, workplace: a.workplace});
    }
    if (a.otherAffiliation) add(a.otherAffiliation.institution, {...evidence, role: a.otherAffiliation.role});
  }
  // Keep the latest dated credit for each distinct role in the overview.
  const groups = Map.groupBy(links, link => link.institution.id);
  return Array.from(groups.values(), group => {
    const institution = group[0].institution;
    const roles = group.filter((link, index) => group.findIndex(other =>
      other.role === link.role && other.fromAppearance === link.fromAppearance &&
      other.workplace === link.workplace) === index);
    const workplace = roles.find(link => link.workplace && link.workplace !== institution.name)?.workplace;
    return {institution, roles, workplace};
  });
}

export const guestAffiliations = new Map(guests.map(guest => [guest.id, affiliationsFor(guest)]));

export function guestsAtInstitution(id: string) {
  return guests.filter(person => guestAffiliations.get(person.id)?.some(link => link.institution.id === id));
}

const guestSlots = guests.flatMap(guest => guest.appearances.filter(a => !a.stationContributor).flatMap(appearance =>
  appearance.slots.map(slot => ({id: slot.id, guest, href: appearanceHref(guest.id, appearance),
    institutionId: appearance.institution, affiliationRole: appearance.affiliationRole, workplace: appearance.workplace}))
));
export const guestsBySlot = Map.groupBy(guestSlots, row => row.id);
