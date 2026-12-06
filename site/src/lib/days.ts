import { data } from "./data";

const calendar = new Intl.DateTimeFormat("sv-SE", {
  year: "numeric", month: "2-digit", day: "2-digit", timeZone: "Europe/Prague",
});
export const pragueDay = (stamp: string) => calendar.format(new Date(stamp));

/** One public recording match per transmission, including repeats. */
function dailyPackets() {
  if (data.mode !== "observed") return [];
  const timings = new Map(data.airtime.filter(row => row.slotId !== null).map(row => [row.slotId, row]));
  const matches = data.broadcasts.flatMap(episode => episode.slots.map(slot => {
    const timing = timings.get(slot.id);
    return {
      id: slot.id, start: slot.start, end: slot.end, repeat: slot.repeat,
      programmeQuote: slot.programmeQuote, repeatCandidateOf: slot.repeatCandidateOf,
      show: episode.show, topic: episode.topic, recording: episode.source, schedule: slot.source,
      creditSource: episode.creditSource ?? null, organizations: episode.organizations,
      externalGuests: timing?.externalGuests ?? null, estimatedMinutes: timing?.minutes ?? null,
    };
  }));
  const byDay = Map.groupBy(matches, row => pragueDay(row.start));
  const excerptsByDay = Map.groupBy(data.excerpts, clip => clip.date);
  const hoursByDay = Map.groupBy(data.stationCues, hour => pragueDay(hour.start));
  const schedules = [
    ...data.days.map(schedule => ({schedule, entries: data.scheduleEntries?.[schedule.date] ?? null, airings: byDay.get(schedule.date) ?? [], outsideWindow: false})),
    ...Object.values(data.additionalSchedules ?? {}).map(item => ({...item, outsideWindow: true})),
  ];
  return schedules.map(({schedule: day, entries, airings, outsideWindow}) => ({
    version: 1, mode: data.mode, station: data.station, date: day.date, timeZone: "Europe/Prague",
    excerpts: excerptsByDay.get(day.date) ?? [], stationCues: hoursByDay.get(day.date) ?? [],
    ...(data.programmePresenters?.[day.date] && {programmePresenters: data.programmePresenters[day.date]}),
    schedule: day, entries, ...(outsideWindow ? {outsideWindow: true} : {}), airings: airings.sort((a, b) =>
      Date.parse(a.start) - Date.parse(b.start) || a.id - b.id),
  }));
}
export const dayPackets = dailyPackets();

const evidencedTerms = dayPackets.flatMap(day => day.airings.filter(slot =>
  slot.programmeQuote && !slot.repeatCandidateOf))
  .sort((left, right) => Date.parse(left.start) - Date.parse(right.start));
const termsByEdition = Map.groupBy(evidencedTerms, slot => JSON.stringify([slot.show, slot.recording]));

export function earlierTerm(repeat: (typeof dayPackets)[number]["airings"][number]) {
  if (!repeat.repeat || !repeat.programmeQuote) return;
  const terms = termsByEdition.get(JSON.stringify([repeat.show, repeat.recording])) ?? [];
  const matches = terms.filter(slot => slot.programmeQuote === repeat.programmeQuote &&
    Date.parse(slot.start) < Date.parse(repeat.start));
  const originals = matches.filter(slot => !slot.repeat);
  if (originals.length === 1) return originals[0];
  return matches.findLast(slot => slot.repeat);
}
