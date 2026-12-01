import pictures from "../../../data/research/profile-images.json";
import guestProfiles from "../../../data/research/public-guest-profiles.json";
import {data} from "./data";
import {dayPackets, pragueDay} from "./days";
import {anchor, organizations} from "./broadcasts";

export const photos: Record<string, {source:string; credit:string; license:string; alt?:string}> = pictures;
type Appearance = (typeof guestProfiles)[number]["appearances"][number];
const airings = dayPackets.flatMap(day => day.airings);
const byRecording = Map.groupBy(airings, airing => airing.recording);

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
  ? guestProfiles.map(guest => ({...guest, appearances: guest.appearances
      .map(appearance => {
        const clip = excerptBySource.get(appearance.url);
        const excerpt = clip?.show === appearance.show && clip.date === appearance.date ? clip : undefined;
        const excerptBlock = excerpt && guestExcerptBlock(excerpt, appearance.excerptSlotId);
        return {...appearance, slots: appearanceSlots(appearance), excerpt, excerptBlock};
      })
      .filter(a => a.exactSlotUnknown
        ? dayPackets.some(day => day.date === a.date && day.entries?.some(slot => slot.title === a.show))
        : (data.first <= a.date && a.date <= data.last) || a.slots.length > 0)
    })).filter(guest => guest.appearances.length > 0)
  : [];

export const guestsByExcerpt = Map.groupBy(
  guests.flatMap(guest => guest.appearances.filter(a => a.excerpt).map(a => ({source: a.url, guest, blockId: a.excerptBlock?.id}))),
  row => row.source
);

const curated = new Map(data.institutions.map(profile => [profile.name, profile]));
const broadcasts = new Map(organizations.map(org => [org.name, org]));
const names = new Set([...curated.keys(), ...broadcasts.keys()]);
export const institutions = Array.from(names, name => {
  const profile = curated.get(name);
  return {id:profile?.id ?? anchor(name), name, profile, broadcasts:broadcasts.get(name)};
}).sort((a,b) => a.name.localeCompare(b.name, "cs"));
if (new Set(institutions.map(item => item.id)).size !== institutions.length) {
  throw new Error("Two institutions share a profile URL");
}
export const institutionByName = new Map(institutions.map(item => [item.name, item]));

export function guestsAtInstitution(id: string) {
  return guests.filter(person => person.appearances.some(appearance =>
    appearance.institution === id || appearance.otherAffiliation?.institution === id));
}

const guestSlots = guests.flatMap(guest => guest.appearances.flatMap(appearance =>
  appearance.slots.map(slot => ({id: slot.id, guest, institutionId: appearance.institution, affiliationRole: appearance.affiliationRole, workplace: appearance.workplace}))
));
export const guestsBySlot = Map.groupBy(guestSlots, row => row.id);
