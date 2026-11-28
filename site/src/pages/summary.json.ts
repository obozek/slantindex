import { data } from "../lib/data";
import type { Axis } from "../lib/data";

export function GET() {
  const selection = data.views.prehled.filters.externi.summary;
  function reading(axis: Axis) {
    const { index, coverage, reasons } = selection.axes[axis].time;
    return { index, coverage, reasons };
  }
  const audit = data.researchWindow;
  return Response.json({
    version: 1,
    mode: data.mode,
    station: data.station,
    period: { first: data.first, last: data.last, timeZone: "Europe/Prague" },
    axes: { economic: reading("economic"), cultural: reading("cultural") },
    schedule: { availableDays: data.recovered, slots: data.slots },
    matched: {
      recordings: data.broadcasts.length,
      airings: data.broadcasts.reduce((count, episode) => count + episode.slots.length, 0),
    },
    auditedSample: audit ? {
      guests: audit.guests, recordings: audit.episodes, airings: audit.airings, estimatedMinutes: audit.minutes,
    } : null,
  });
}
