import {data, entityUrl} from "./data";
import {pragueDay} from "./days";
import {institutions, guests} from "./profiles";
import {countParticipation, participationPeriods} from "./participation";
import type {Participation} from "./participation";

type ProfileAppearance = (typeof guests)[number]["appearances"][number];
type ProgrammeSlot = {id: number; start: string; repeat: boolean};
type Programme = {show: string; date: string; source: string; creditSource?: string; slots: ProgrammeSlot[]};
const programmeFiles = import.meta.glob<Programme[]>("../../../data/research/broadcasts/*.json", {
  eager: true,
  import: "default",
});
const programmes = data.mode === "observed" ? Object.values(programmeFiles).flatMap(rows =>
  rows.map(({show, date, source, creditSource, slots}) => ({
    show, date, source, creditSource,
    slots: slots.map(({id, start, repeat}) => ({id, start, repeat})),
  })),
) : [];
const byEdition = Map.groupBy(programmes, ep => ep.source);
const byCredit = Map.groupBy(programmes, ep => ep.creditSource);

function programmeFor(appearance: ProfileAppearance) {
  if (appearance.exactSlotUnknown) return undefined;
  const matches = (candidates: typeof programmes) => candidates.filter(ep =>
    ep.show === appearance.show &&
    (ep.date === appearance.date || ep.slots.some(slot => pragueDay(slot.start) === appearance.date)));
  const edition = matches(byEdition.get(appearance.archiveUrl ?? appearance.url) ?? []);
  if (edition.length === 1) return edition[0];
  const credited = matches(byCredit.get(appearance.url) ?? []);
  return credited.length === 1 ? credited[0] : undefined;
}

// Only affiliations evidenced for an appearance count. Standalone biographies
// and the organisation names in the programme are insufficient to count guests.
const profileCredits = guests.flatMap(guest => guest.appearances.filter(a => !a.stationContributor).flatMap(appearance => {
  const ids = new Set([appearance.institution, appearance.otherAffiliation?.institution]);
  return Array.from(ids).filter((id): id is string => Boolean(id)).map(institution => ({
    institution, guest, appearance, programme: programmeFor(appearance),
    role: institution === appearance.institution
      ? appearance.affiliationRole ?? appearance.workplace ?? "Doložená vazba"
      : appearance.otherAffiliation!.role,
  }));
}));

export const institutionAppearanceCredits = Map.groupBy(
  profileCredits.toSorted((a, b) => b.appearance.date.localeCompare(a.appearance.date)),
  row => row.institution,
);

const profileRows: Participation[] = profileCredits.map(({institution, guest, appearance, programme}) => ({
  institution, guest: guest.id,
  edition: JSON.stringify([appearance.show, programme?.source ?? appearance.slots[0]?.recording ?? appearance.archiveUrl ?? appearance.url]),
  date: appearance.date,
  slots: (programme?.slots ?? appearance.slots).map(slot => ({
    id: String(slot.id), day: pragueDay(slot.start), repeat: slot.repeat,
  })),
}));

const ledgerAirings = Map.groupBy(Object.values(data.records.airing)
  .filter(airing => airing.station === data.station), airing => airing.episode);
const ledgerRows: Participation[] = Object.values(data.records.episode).flatMap(episode => {
  const slots = (ledgerAirings.get(episode.id) ?? []).map(airing => ({
    id: airing.id, day: pragueDay(airing.start), repeat: airing.kind === "repeat",
  }));
  if (!slots.length) return [];
  return Object.entries(episode.appearances).flatMap(([guest, credit]) =>
    credit.represents && credit.roles.includes("guest") ? [{
      institution: credit.represents, guest, edition: episode.id, date: episode.made ?? slots[0].day, slots,
    }] : [],
  );
});

const allRows = [...profileRows, ...ledgerRows];
const last = [data.last, ...Object.keys(data.additionalSchedules ?? {})].sort().at(-1)!;
// The participation window follows documented transmissions. An archival
// premiere outside the tracked schedules is provenance, not another airing.
const participationDays = allRows.flatMap(row => row.slots.length ? row.slots.map(slot => slot.day) : [row.date]);
const first = [data.first, ...participationDays].sort()[0];
const names = new Map(institutions.map(it => [it.id, {name: it.name, href: "/instituce/" + it.id + "/"}]));
for (const entity of Object.values(data.records.entity)) {
  if (entity.type !== "person") names.set(entity.id, {name: entity.name, href: entityUrl(entity.id)});
}

export const institutionParticipation = participationPeriods(last, first).map(period => {
  const totals = countParticipation(allRows, period);
  const rows = Array.from(totals, ([id, count]) => {
    const institution = names.get(id);
    if (!institution) throw new Error("Missing institution: " + id);
    return {id, ...institution, ...count};
  })
    .sort((a, b) => b.guests - a.guests || b.editions - a.editions || a.name.localeCompare(b.name, "cs"));
  return {period, totals, rows};
});
