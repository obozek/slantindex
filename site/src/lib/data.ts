import input from "../generated/release.json";

export type Axis = "economic" | "cultural";
export type Applied = {subject: string | null; assessment: string | null; score: number | null; status: string};
export type Credit = {person: string; airing: string; episode: string; roles: string[]; seconds: number;
  original: boolean; estimated: number; axes: Record<Axis, Applied>};
export type Measure = {index: number | null; coverage: number | null; reviewed: number | null;
  sensitivity: number[] | null; bins: Record<string, number>; missing: Record<string,number>;
  total: number; eligible:number; excluded:number; guests:number; appearances:number; reasons:string[]};
export type Summary = {axes: Record<Axis,Record<"time"|"episode",Measure>>; seconds:number;
  estimated:number; voiceCount:number; originals:number|null; voices:[string,number][]; largestShare:number|null};
export type Point = {end:string; start:string; days:number; length:number; economic:number|null; cultural:number|null;
  credits?:[string,string,number,number,boolean][]};
export type Selection = {summary:Summary; credits:Credit[]; trendWindow?:number; trend?:Point[]};
export type View = {recordings?:Broadcast[];first:string;kind:string; title:string; filters:Record<string,Selection>; commentary?:Credit[]};
export type Day = {date:string; available:boolean; source:string|null; slots?:number; repeatSlots?:number;
  secondsInDay?:number; coveredSeconds?:number; unknownRepeatSlots?:number; missingShowId?:number};
type Appearance = {exclusions?:Partial<Record<Axis,{reason:string;quote:string;source:string;author:string;date:string}>>;roles:string[]; capacity:string; represents:string|null; source:string; passage:string};
type Records = {
  entity:Record<string,{id:string;name:string;type:string}>;
  show:Record<string,{id:string;name:string;genre:string}>;
  episode:Record<string,{id:string;title:string;source:string;show:string;made:string|null;appearances:Record<string,Appearance>}>;
  airing:Record<string,{id:string;episode:string;start:string;end:string;kind:string;source:string;station:string;segments?:{start:number;end:number;people:string[];complete:boolean;estimated:boolean}[]}>;
  assessment:Record<string,{subject:string;axis:Axis;score:number|null;status:string;reason:string;
    evidence:{author:string;date:string;quote:string;url:string;locator?:string}|null;
    since:string;until:string|null;revision:number;reviewedAt:string}>;
};
type InstitutionProfile = {logoRules?:string; axisNotes?:{axis:Axis; reason:string; date:string; document:string; url:string}[]; verification?:{first:string; last:string; text:string; source:string}; id:string; name:string; kind:string; description:string; about:string;
  finding:string; publication:string; example:{date:string; show:string; topic:string; url:string}};
export type Broadcast = {show:string; date:string; topic:string; source:string; creditSource?:string; listedGuestCount?:number; creditAudio?:{url:string;sha256:string}; clips?:{topic:string;source:string;archiveSeconds:number;announcementConflict?:{announcedTopic:string;intro:[number,number];exit:[number,number];content:[number,number]};authorRole?:{role:"station_commentator"|"external_commentator";source:string};editionWindows?:[number,number][];creditCues?:{kind:"author"|"reader"|"capacity";window:[number,number]}[]}[]; organizations:string[];
  slots:{id:number;start:string;end:string;repeat:boolean;source:string;programmeQuote?:string;repeatCandidateOf?:number;
    interviewCues?:{audio:string;sha256:string;windows:{intro:[number,number];exit:[number,number];recording?:{url:string;sha256:string};roles?:string[];recordedInsertWindows?:[number,number][];matchedReferenceWindows?:[number,number][];aircheck?:{url:string;sha256:string};verifiedCoreSeconds?:number}[]}}[]};
export type Excerpt = {show:string; date:string; source:string; slotId:number; start:string; schedule:string;
  audio:{url:string;sha256:string}; aircheck:{url:string;sha256:string}; segments:{
    kind:"interview"|"sequential_interview"|"joint_interview"|"correspondent_report";
    intro:[number,number];exit:[number,number];coreSeconds:number;aircheckWindows?:[number,number][];aircheck?:{url:string;sha256:string;slotId:number;start:string}}[]};
type Coverage = {scoredMinutes:number; scoredGuests:number; firstAppearances:number; coverage:number|null; missingMinutes:number};
type ReviewedPosition = Records["assessment"][string] & {organization:string|null; counterevidence:string; origin:string; ruleVersion:string};
type Relevance = "excluded" | "awaiting" | "relevant";
type ContributionCorrection = {fromRevision:number; toRevision:number; fromStatus:Relevance; toStatus:Relevance;
  fromAssessment:string|null; toAssessment:string|null; date:string; origin:string; ruleVersion:string; reason:string; source:string};
export type ReviewedContribution = {scopeSource?:string; assessment?:string|null; subject?:string; status:Relevance;
  axis:Axis; person:string; reason:string; source:string; quote:string; author:string; date:string; slots:number[];
  recording:string; premiereSlot?:number; creditMethod?:"equal-share"; participantCount?:number;
  revision?:number; reviewedAt?:string; origin?:string; ruleVersion?:string; corrections?:ContributionCorrection[]};
type TextReviews = {assessments:Record<string,ReviewedPosition>; decisions:ReviewedContribution[];
  unmatchedEditions?:(Pick<Broadcast,"source"|"creditSource"|"date"|"show"|"topic"|"listedGuestCount"|"organizations">
    & {programmeCandidates?:{id:number; quote:string}[]})[]};
type ResearchWindow = {assessments?:Record<string,ReviewedPosition>; decisions?:ReviewedContribution[];organizationMinutes:Record<string,number>;first:string; last:string; minutes:number; guests:number; airings:number; episodes:number;
  shows:Record<string,{minutes:number; guests:number; episodes:number; airings:number}>;
  approved:Record<Axis,Coverage>; includingProposals:Record<Axis,Coverage>};
type PositionSource = {organization:string; axis:Axis; date:string; quote:string; url:string; locator:string};
type StationHour = {slotId:number;show:string;start:string;schedule:string;audio:{url:string;sha256:string};
  segments:{kind:string;intro:[number,number];exit:[number,number]}[]};
type ScheduleEntry = {id:number; start:string; end:string; title:string; showId:number|null; repeat:boolean|null};
type ProgrammePresenter = {slotId:number; name:string; quote:string; source:string};
type ProgrammeInventory = Record<string, {scheduled:number; matched:number; withExternal:number}>;
type Timing = {slotId:number|null; externalGuests:number; show:string; start:string; end:string;
  minutes:number; recording:string; schedule:string};
type AdditionalAiring = {id:number; start:string; end:string; repeat:boolean; programmeQuote?:string; repeatCandidateOf?:number; show:string; topic:string; recording:string; schedule:string;
  creditSource:string|null; organizations:string[]; externalGuests:null; estimatedMinutes:null};
type Release = {additionalSchedules?:Record<string,{schedule:Day;entries:ScheduleEntry[];airings:AdditionalAiring[]}>;station:string;stationCues:StationHour[];excerpts:Excerpt[];scheduleEntries:Record<string,ScheduleEntry[]>|null;programmePresenters?:Record<string,ProgrammePresenter[]>;programmeInventory:ProgrammeInventory|null;emptyTrends:Record<string,Point[]>;airtime:Timing[];positionSources:PositionSource[]; researchWindow:ResearchWindow|null; textReviews?:TextReviews; broadcasts:Broadcast[];institutions:InstitutionProfile[];mode:"demo"|"observed";first:string;last:string;days:Day[];archive:Day[];recovered:number;
  slots:number|null; repeats:number|null; coveredSeconds:number|null;knownBroadcasts:number;views:Record<string,View>;
  records:Records;ledger:Record<string,{axes:Record<Axis,Applied>;roles:string[];seconds:number;estimated:number}>};
export const data = input as unknown as Release;
export const axes:Axis[] = ["economic","cultural"];
export const axisName = {economic:"Ekonomická osa", cultural:"Kulturní osa"};
export const ends = {economic:["Menší přerozdělování","Větší přerozdělování"],
  cultural:["Konzervativní postoje","Progresivní postoje"]};
export const roleNames:Record<string,string>={guest:"host", commentator:"externí komentář", staff:"redakční komentář", presenter:"moderování"};
export const filters:Record<string,string>={externi:"Hosté a externí komentáře",hoste:"Hosté",komentatori:"Externí komentáře",
  redakce:"Redakční komentáře",moderatori:"Moderování",vsichni:"Všechny role"};
export const reasons:Record<string,string>={guests:"méně než 3 hosté se skóre",appearances:"méně než 10 vystoupení se skóre v premiérách",
  schedule:"neúplný program za období", coverage:"pokrytí skórem pod 60 % nebo chybí jmenovatel"};
export const statuses:Record<string,string>={unclassified:"stav revize není zveřejněn",scored:"zařazeno",disputed:"rozporné podklady",insufficient:"nedostatek podkladů",
  excluded:"Mimo rozsah osy",inapplicable:"osa se neuplatní",awaiting:"čeká na posouzení"};
export const kinds:Record<string,string>={station:"Stanice",show:"Pořad",person:"Osoba",institution:"Instituce",journalist:"Novinář"};
export const airKinds:Record<string,string>={first:"Ověřená premiéra na stanici", repeat:"Repríza", unknown:"Premiéra neověřena"};
export const number=(n:number|null,digits=1) => n===null ? "—" : n.toLocaleString("cs-CZ",{maximumFractionDigits:digits});
export const signed=(n:number|null) => n===null ? "—" : (n>0?"+":"")+number(n,2);
export const percentage=(n:number|null) => n===null?"—":number(100*n)+" %";
const pragueDate = new Intl.DateTimeFormat("cs-CZ",{dateStyle:"medium",timeZone:"Europe/Prague"});
export const dateText=(d:string) => pragueDate.format(new Date(d));
const pragueTime = new Intl.DateTimeFormat("cs-CZ",{dateStyle:"medium",timeStyle:"short",timeZone:"Europe/Prague"});
export const timeText=(d:string) => pragueTime.format(new Date(d));
export const entityUrl=(id:string) => "/"+(data.records.entity[id].type==="person"?"osoba":"instituce")+"/"+id+"/";
export const viewUrl=(slug:string,filter="externi") => (slug==="prehled"?"":"/"+slug)+(filter==="externi" ? "/" : "/role/"+filter+"/");
export const evidenceUrl=(url:string) => url.startsWith("#") ? "/metodika/"+url : url;
export const name=(k:string) => data.records.entity[k].name;
