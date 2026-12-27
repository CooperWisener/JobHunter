import type { FlagReason, ImportResult, Job, Profile, SearchForm, Work } from "./types";

export const BLANK: SearchForm = {
  titles: [], cities: [], radius: 25, remote: "yes", levels: ["entry"], include_unclear: true,
  posted_within_days: 14, job_type: null, min_salary: null, exclude_words: [],
  sites: ["indeed", "glassdoor"], closeness: "similar", results_per_search: 25,
};
export const MAX_TITLES = 5;
export const MAX_CITIES = 5;

/** How many searches each site has to run. */
export function searchesPerSite(f: SearchForm): number {
  const places = (f.remote === "only" ? 0 : f.cities.length) + (f.remote === "no" ? 0 : 1);
  return f.titles.length * places;
}

/** Rough wait in seconds. Sites are searched at the same time, so the slowest one decides. */
export function estimateSeconds(f: SearchForm): number {
  return searchesPerSite(f) * (f.sites.includes("linkedin") ? 30 : 8);
}

export const durationText = (s: number) => (s < 90 ? `about ${s} seconds` : `about ${Math.round(s / 60)} minutes`);

export const siteName = (s: string) => ({ indeed: "Indeed", glassdoor: "Glassdoor", linkedin: "LinkedIn" })[s] ?? s;

const joinWords = new Intl.ListFormat("en", { type: "conjunction" });
export const listText = (items: string[]) => joinWords.format(items);

export function placesText(f: SearchForm): string {
  if (f.remote === "only") return "remote only";
  const near = `within ${f.radius} miles of ${f.cities.length > 2 ? `${f.cities.length} cities` : listText(f.cities)}`;
  return f.remote === "yes" ? `${near}, plus remote` : near;
}

/** Reads "chicago il", "Chicago, IL" or just "chicago" (when it's one of the suggestions). */
export function parseCity(text: string, suggestions: string[]): string | null {
  const t = text.trim().replace(/\s+/g, " ");
  const known = suggestions.find((c) => c.toLowerCase().replace(",", "") === t.toLowerCase().replace(",", "") || c.toLowerCase().split(",")[0] === t.toLowerCase());
  if (known) return known;
  const m = /^([^,]{2,60}?)\s*,\s*([a-z]{2})$/i.exec(t);
  return m && `${m[1]}, ${m[2].toUpperCase()}`;
}

export type SortKey = "match" | "title" | "company" | "location" | "level" | "experience" | "pay_sort" | "date_posted" | "source";
export interface Sort { key: SortKey; desc: boolean }
/** Numbers and dates start with the highest or newest first; words start from A. */
export const startsDescending = (key: SortKey) => key === "match" || key === "pay_sort" || key === "date_posted";

const LEVEL_ORDER = ["Entry", "Likely entry", "Mid", "Likely experienced", "Senior", "Unclear"];

function sortValue(j: Job, key: SortKey): string | number | null {
  if (key === "level") return LEVEL_ORDER.indexOf(j.level);
  if (key === "experience") {
    if (j.experience.startsWith("None")) return 0;
    const n = parseFloat(j.experience);
    return Number.isNaN(n) ? null : j.experience.includes("month") ? n / 12 : n;
  }
  const v = j[key];
  return typeof v === "string" ? v.toLowerCase() || null : v;
}

export function sortJobs(jobs: Job[], { key, desc }: Sort): Job[] {
  return [...jobs].sort((a, b) => {
    const x = sortValue(a, key), y = sortValue(b, key);
    if (x === y) return b.match - a.match;
    if (x === null) return 1; // blanks go last either way
    if (y === null) return -1;
    return (x < y ? -1 : 1) * (desc ? -1 : 1);
  });
}

export function filterJobs(jobs: Job[], text: string, level: string, title = ""): Job[] {
  const words = text.toLowerCase().split(/\s+/).filter(Boolean);
  return jobs.filter((j) => {
    if ((level && j.level !== level) || (title && j.searched_title !== title)) return false;
    const all = `${j.title} ${j.company} ${j.location} ${j.source}`.toLowerCase();
    return words.every((w) => all.includes(w));
  });
}

/** Whether a job clearly requires more than a bachelor's degree. */
export const needsGraduateDegree = (j: Job) => j.degree === "Master's" || j.degree === "Doctorate";
/** Someone who has a graduate degree, or is working on one, shouldn't have those jobs hidden. */
export const hasGraduateDegree = (p: Profile) =>
  p.education.some((e) => /\b(master|m\.?s\.?c?|m\.?a|mba|meng|m\.?ed|ph\.?d|doctor|j\.?d|m\.?d)\b/i.test(e.degree.replace(/masters|master's/i, "master").replace(/doctorate|doctoral/i, "doctor")));

export const FLAGS: Record<FlagReason, string> = { not_interested: "Not interested", not_qualified: "Not qualified" };

export function postedText(iso: string | null, today = new Date()): string {
  if (!iso) return "Not listed";
  const [y, m, d] = iso.split("-").map(Number);
  const days = Math.round((Date.UTC(today.getFullYear(), today.getMonth(), today.getDate()) - Date.UTC(y, m - 1, d)) / 86_400_000);
  return days <= 0 ? "Today" : days === 1 ? "Yesterday" : `${days} days ago`;
}

export interface Block { kind: "heading" | "text" | "list"; lines: string[] }

/** Job sites send descriptions as rough markdown. Turn that into simple blocks of plain text. */
export function parseDescription(raw: string): Block[] {
  const blocks: Block[] = [];
  const decode: Record<string, string> = { "&amp;": "&", "&nbsp;": " ", "&#xa;": "\n", "&lt;": "<", "&gt;": ">", "&quot;": '"', "&#39;": "'" };
  const text = raw.replace(/&(amp|nbsp|lt|gt|quot|#39|#xa);/gi, (m) => decode[m.toLowerCase()] ?? m);
  let gap = true;
  for (const line of text.split("\n")) {
    const s = line.trim();
    if (!s || /^[-=_*]{3,}$/.test(s)) { gap = true; continue; }
    const bullet = /^(?:[*+\-•])\s+(.*)$/.exec(s);
    const heading = !bullet && (/^#{1,6}\s/.test(s) || /^\*\*[^*]+\*\*:?$/.test(s));
    const clean = (bullet ? bullet[1] : s)
      .replace(/^#{1,6}\s+/, "").replace(/\[([^\]]+)\]\([^)]*\)/g, "$1").replace(/\*\*|__/g, "").replace(/\\(.)/g, "$1").trim();
    if (!clean) continue;
    const kind = bullet ? "list" : heading ? "heading" : "text";
    const last = blocks.at(-1);
    if (last?.kind === kind && (kind === "list" || (kind === "text" && !gap))) last.lines.push(clean);
    else blocks.push({ kind, lines: [clean] });
    gap = false;
  }
  return blocks;
}

/** What each single-value part of the profile is called, on the Profile page and when applying. */
export const PROFILE_LABELS: Partial<Record<keyof Profile, string>> = {
  first_name: "First name", last_name: "Last name", preferred_name: "Preferred name", email: "Email", phone: "Phone",
  street: "Street address", city: "City", state: "State", zip: "ZIP code", country: "Country",
  linkedin: "LinkedIn", github: "GitHub", website: "Website or portfolio",
  work_authorized: "Authorized to work in the US?", needs_sponsorship: "Need visa sponsorship, now or later?",
  start_date: "Earliest start date", pay: "Pay expectations", heard_about: "How did you hear about the job?", relocate: "Willing to relocate?", travel: "Willing to travel?",
  skills: "Skills", cover_letter: "Cover letter template",
};

/** Details found in a resume that the profile doesn't already say. */
export function newDetails(have: Profile, found: Partial<Profile>): Partial<Profile> | null {
  const fresh = Object.entries(found).filter(([k, v]) => k !== "work" && have[k as keyof Profile] !== v);
  if (found.work && matchJobs(have.work, found.work).length) fresh.push(["work", found.work]);
  return fresh.length ? Object.fromEntries(fresh) : null;
}

/** A job from a resume, and the saved job it's about, if there is one. */
export interface FoundJob { job: Work; at: number }
const sameName = (a: string, b: string) => a.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "") === b.toLowerCase().replace(/[^\p{L}\p{N}]/gu, "");

/** Jobs in a resume that are new, or that say something the saved job doesn't. */
export function matchJobs(have: Work[], found: Work[]): FoundJob[] {
  const taken = new Set<number>();
  const pairs = found.map((job) => {
    const same = have.map((_, i) => i).filter((i) => !taken.has(i) && sameName(have[i].employer, job.employer) && sameName(have[i].title, job.title));
    const at = same.find((i) => have[i].start === job.start) ?? same[0] ?? -1;
    if (at >= 0) taken.add(at);
    return { job, at };
  });
  return pairs.filter(({ job, at }) => at < 0 || JSON.stringify(mergeJob(have[at], job)) !== JSON.stringify(have[at]));
}

/** Dates and whether it's current come from the resume. Anything else already typed is kept. */
export function mergeJob(old: Work, job: Work): Work {
  return { ...old, location: old.location || job.location, description: old.description || job.description,
    start: job.start || old.start, end: job.current ? "" : job.end || old.end, current: job.current };
}

/** Adds the chosen jobs: current ones first, then the most recent. */
export function addJobs(have: Work[], chosen: FoundJob[]): Work[] {
  const next = have.map((w, i) => { const c = chosen.find((x) => x.at === i); return c ? mergeJob(w, c.job) : w; });
  const began = (w: Work) => { const m = /^(?:(\d{1,2})\/)?(\d{4})$/.exec(w.start.trim()); return m ? Number(m[2]) * 12 + Number(m[1] ?? 0) : 0; };
  return [...next, ...chosen.filter((c) => c.at < 0).map((c) => c.job)].sort((a, b) => Number(b.current) - Number(a.current) || began(b) - began(a));
}

export const jobDates = (w: Work) => [w.start, w.current ? "now" : w.end].filter(Boolean).join(" to ");

const filled = (row: object) => Object.values(row).some((v) => typeof v === "string" && v.trim());
/** Leave out entries that were added but never filled in. */
export const tidyProfile = (p: Profile): Profile =>
  ({ ...p, work: p.work.filter(filled), education: p.education.filter(filled), answers: p.answers.filter(filled) });

/** What you're editing, plus anything saved from elsewhere since, such as by the extension. Your own edits win. */
export function mergeSaved(draft: Profile, before: Profile, now: Profile): Profile {
  const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
  const next = { ...draft } as Record<string, unknown>;
  for (const k of Object.keys(now) as (keyof Profile)[]) if (same(draft[k], before[k])) next[k] = now[k];
  if (same(draft.answers, before.answers)) return next as unknown as Profile;
  const answers = [...draft.answers];
  for (const a of now.answers.filter((x) => !before.answers.some((b) => same(b, x)))) {
    const at = answers.findIndex((x) => x.question === a.question);
    if (at < 0) answers.push(a);
    else if (before.answers.some((b) => same(b, answers[at]))) answers[at] = a;
  }
  return { ...next, answers } as unknown as Profile;
}

export const fileSize = (bytes: number) => (bytes < 1_000_000 ? `${Math.max(1, Math.round(bytes / 1000))} KB` : `${(bytes / 1_000_000).toFixed(1)} MB`);

export function dateText(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-US", { year: "numeric", month: "long", day: "numeric" });
}

export function shortDate(iso: string): string {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-US", { year: "numeric", month: "short", day: "numeric" });
}

/** What an import did, such as "Added 45 jobs. 3 were already in your list." */
export function importedText({ added, already, matched, maybe }: Pick<ImportResult, "added" | "already" | "matched" | "maybe">): string {
  const jobs = (n: number) => `${n.toLocaleString()} ${n === 1 ? "job" : "jobs"}`;
  const out = [added ? `Added ${jobs(added)}.` : "Nothing new to add."];
  if (already) out.push(`${already.toLocaleString()} ${already === 1 ? "was" : "were"} already in your list.`);
  const found = [matched && `${jobs(matched)} ${matched === 1 ? "is" : "are"} now marked as applied`, maybe && `${jobs(maybe)} might be ${maybe === 1 ? "one" : "ones"} you applied to`].filter(Boolean);
  if (found.length) out.push(`In your saved results, ${found.join(" and ")}.`);
  return out.join(" ");
}

export interface KitGroup { title: string; rows: [label: string, value: string][] }

/** The saved answers in the order forms usually ask for them. Anything left blank is skipped. */
export function kitGroups(p: Profile): KitGroup[] {
  const pick = (...keys: (keyof Profile)[]) => keys.map((k): [string, string] => [PROFILE_LABELS[k]!, p[k] as string]);
  const groups: KitGroup[] = [
    { title: "Contact details", rows: [
      ["Full name", p.first_name && p.last_name ? `${p.first_name} ${p.last_name}` : ""],
      ...pick("first_name", "last_name", "preferred_name", "email", "phone", "street", "city", "state", "zip", "country")] },
    { title: "Links", rows: pick("linkedin", "github", "website") },
    { title: "Common questions", rows: pick("work_authorized", "needs_sponsorship", "start_date", "pay", "heard_about", "relocate", "travel") },
    { title: "Your own answers", rows: p.answers.map((a) => [a.question || "Answer", a.answer]) },
    ...p.work.map((w, i): KitGroup => ({ title: `Work history ${i + 1}`, rows: [
      ["Job title", w.title], ["Employer", w.employer], ["Location", w.location], ["Start", w.start], ["End", w.current ? "Present" : w.end], ["What you did", w.description]] })),
    ...p.education.map((s, i): KitGroup => ({ title: `Education ${i + 1}`, rows: [
      ["School", s.school], ["Degree", s.degree], ["Field of study", s.subject], ["Start", s.start], ["End", s.end]] })),
    { title: "Skills and cover letter", rows: pick("skills", "cover_letter") },
  ];
  return groups.map((g) => ({ ...g, rows: g.rows.filter(([, v]) => v.trim()) })).filter((g) => g.rows.length);
}
