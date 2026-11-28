import {data} from "./data";
import type {Broadcast} from "./data";

export const shows = Array.from(Map.groupBy(data.broadcasts, ep => ep.show))
  .sort(([a], [b]) => a.localeCompare(b, "cs"));

const groups = new Map<string, Broadcast[]>();
for (const episode of data.broadcasts) {
  for (const organization of episode.organizations) {
    const list = groups.get(organization) ?? [];
    list.push(episode);
    groups.set(organization, list);
  }
}
export const slotCount = (episodes: Broadcast[]) =>
  episodes.reduce((count, ep) => count + ep.slots.length, 0);
export const organizations = Array.from(groups, ([name, episodes]) => ({
  name, episodes, slots: slotCount(episodes),
})).sort((a, b) => b.slots - a.slots || b.episodes.length - a.episodes.length || a.name.localeCompare(b.name, "cs"));

export const anchor = (name: string) => name.toLowerCase().normalize("NFD")
  .replace(/\p{M}+/gu, "").replace(/[^a-z0-9]+/g, "-").replace(/-$/, "");
