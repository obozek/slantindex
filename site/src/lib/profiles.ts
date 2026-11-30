import pictures from "../../../data/research/profile-images.json";
import guestProfiles from "../../../data/research/public-guest-profiles.json";
import {data} from "./data";
import {anchor, organizations} from "./broadcasts";

export const photos: Record<string, {source:string; credit:string; license:string}> = pictures;
const namedRelease = Object.keys(data.records.entity).length > 0;
export const guests = data.mode === "observed" && !namedRelease
  ? guestProfiles.map(guest => ({...guest, appearances: guest.appearances.filter(
      appearance => data.first <= appearance.date && appearance.date <= data.last
    )})).filter(guest => guest.appearances.length > 0)
  : [];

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

type Appearance = (typeof guestProfiles)[number]["appearances"][number];
type Episode = (typeof data.broadcasts)[number];

export function episodeForAppearance(appearance: Appearance) {
  return data.broadcasts.find(episode => episode.show === appearance.show && episode.date === appearance.date &&
    (episode.creditSource === appearance.url || episode.source === appearance.url));
}

const guestSlots = guests.flatMap(guest => guest.appearances.flatMap(appearance =>
  (episodeForAppearance(appearance)?.slots ?? []).map(slot => ({id: slot.id, guest}))
));
export const guestsBySlot = Map.groupBy(guestSlots, row => row.id);
