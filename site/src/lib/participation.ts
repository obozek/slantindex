export type Period = {key: string; label: string; first: string; last: string};
export type Participation = {
  institution: string;
  guest: string;
  edition: string;
  date: string;
  slots: {id: string; day: string; repeat: boolean}[];
};

function daysBefore(last: string, days: number) {
  const date = new Date(last + "T00:00:00Z");
  date.setUTCDate(date.getUTCDate() - days);
  return date.toISOString().slice(0, 10);
}

export function participationPeriods(last: string, first: string): Period[] {
  return [
    {key: "30-dni", label: "30 dní", first: daysBefore(last, 29), last},
    {key: "90-dni", label: "90 dní", first: daysBefore(last, 89), last},
    {key: "historie", label: "Zpracovaná historie", first, last},
  ];
}

export function countParticipation(rows: Participation[], {first, last}: Period) {
  const inside = (day: string) => first <= day && day <= last;
  const institutions = new Map<string, {guests: Set<string>; editions: Set<string>; repeats: Set<string>}>();
  for (const row of rows) {
    const slots = row.slots.filter(slot => inside(slot.day));
    if (row.slots.length ? slots.length === 0 : !inside(row.date)) continue;
    const count = institutions.get(row.institution) ?? {
      guests: new Set<string>(), editions: new Set<string>(), repeats: new Set<string>(),
    };
    institutions.set(row.institution, count);
    count.guests.add(row.guest);
    count.editions.add(row.edition);
    for (const slot of slots) {
      if (slot.repeat) count.repeats.add(slot.id);
    }
  }
  return new Map(Array.from(institutions, ([id, count]) => [id, {
    guests: count.guests.size, editions: count.editions.size, repeats: count.repeats.size,
  }]));
}
