import { createHash } from "node:crypto";
import { data } from "../lib/data";
import type { Axis } from "../lib/data";

export function GET() {
  const selection = data.views.prehled.filters.externi.summary;
  function reading(axis: Axis) {
    const { index, coverage, reasons } = selection.axes[axis].time;
    return { index, coverage, reasons };
  }
  const audit = data.researchWindow;
  const clipLists = data.broadcasts.map(episode => episode.clips ?? []).filter(clips => clips.length);
  const clipSources = clipLists.flatMap(clips => clips.map(clip => clip.source));
  const cueSets = data.broadcasts.flatMap(ep => ep.slots.flatMap(slot => slot.interviewCues ? [slot.interviewCues] : []));
  const measured = cueSets.flatMap(cues => cues.windows.flatMap(w => w.verifiedCoreSeconds === undefined ? [] : [w.verifiedCoreSeconds]));
  return Response.json({
    version: 1,
    dataSha256: createHash("sha256").update(JSON.stringify(data)).digest("hex"),
    mode: data.mode,
    station: data.station,
    period: { first: data.first, last: data.last, timeZone: "Europe/Prague" },
    axes: { economic: reading("economic"), cultural: reading("cultural") },
    schedule: { availableDays: data.recovered, slots: data.slots },
    matched: {
      recordings: data.broadcasts.length,
      airings: data.broadcasts.reduce((count, episode) => count + episode.slots.length, 0),
    },
    archiveClips: {editions: clipLists.length, links: clipSources.length, recordings: new Set(clipSources).size},
    clipTopicConflicts: clipLists.flat().filter(clip => clip.announcementConflict).length,
    clipAuthorRoles: Object.fromEntries((["station_commentator", "external_commentator", "undocumented"] as const).map(role => [
      role, clipLists.flat().filter(clip => (clip.authorRole?.role ?? "undocumented") === role).length
    ])),
    clipCredits: Object.fromEntries((["capacity", "author", "reader"] as const).map(kind => [
      kind, clipLists.flat().filter(clip => clip.creditCues?.some(cue => cue.kind === kind)).length
    ])),
    interviewMeasurements: {interviews: measured.length, verifiedCoreSeconds: measured.reduce((a,b) => a+b, 0)},
    stationCues: {airings: data.stationCues.length, segments: data.stationCues.reduce((n, h) => n + h.segments.length, 0)},
    interviewCues: {airings: cueSets.length, interviews: cueSets.reduce((n, cues) => n + cues.windows.length, 0)},
    excerpts: {recordings: data.excerpts.length, segments: data.excerpts.reduce((n, r) => n + r.segments.length, 0)},
    auditedSample: audit ? {
      guests: audit.guests, recordings: audit.episodes, airings: audit.airings, estimatedMinutes: audit.minutes,
    } : null,
  });
}
