import { describe, expect, it } from "vitest";
import { BLANK, addJobs, dateText, durationText, estimateSeconds, filterJobs, jobDates, kitGroups, matchJobs, hasGraduateDegree, importedText, mergeSaved, needsGraduateDegree, newDetails, parseCity, parseDescription, placesText, postedText, sortJobs, tidyProfile } from "./logic";
import type { Job, Profile, Work } from "./types";

const job = (over: Partial<Job>): Job => ({
  id: "x", match: 90, title: "Data Analyst", searched_title: "Data Analyst", company: "Acme", location: "Chicago, IL", level: "Entry",
  level_reason: "", experience: "Not listed", degree: "", degree_quote: "", pay: "", pay_sort: null, date_posted: null, date_collected: null,
  source: "Indeed", description: "", link: "", application: null, maybe: null, flag: null, ...over,
});
const ids = (jobs: Job[]) => jobs.map((j) => j.id).join("");

describe("sorting", () => {
  const jobs = [job({ id: "a", pay_sort: 50 }), job({ id: "b" }), job({ id: "c", pay_sort: 90 })];
  it("keeps blanks last in both directions", () => {
    expect(ids(sortJobs(jobs, { key: "pay_sort", desc: true }))).toBe("cab");
    expect(ids(sortJobs(jobs, { key: "pay_sort", desc: false }))).toBe("acb");
  });
  it("sorts experience by years, not text", () => {
    const e = [job({ id: "a", experience: "10+ years" }), job({ id: "b", experience: "2-4 years" }),
      job({ id: "c", experience: "6 months" }), job({ id: "d", experience: "None required" })];
    expect(ids(sortJobs(e, { key: "experience", desc: false }))).toBe("dcba");
  });
});

it("filters by every word and by level", () => {
  const jobs = [job({ id: "a" }), job({ id: "b", company: "Zed", level: "Unclear" })];
  expect(ids(filterJobs(jobs, "zed chicago", ""))).toBe("b");
  expect(ids(filterJobs(jobs, "", "Entry"))).toBe("a");
  expect(ids(filterJobs([...jobs, job({ id: "c", searched_title: "Nurse" })], "", "", "Nurse"))).toBe("c");
});

it("describes dates", () => {
  const today = new Date(2026, 11, 26, 23, 50);
  expect(["2026-12-26", "2026-12-25", "2026-12-20", null].map((d) => postedText(d, today)))
    .toEqual(["Today", "Yesterday", "6 days ago", "Not listed"]);
});

it("estimates time from titles, places and sites", () => {
  const f = { ...BLANK, titles: ["Data Analyst"], cities: ["Chicago, IL"] };
  expect(estimateSeconds(f)).toBe(16);
  expect(estimateSeconds({ ...f, titles: ["Data Analyst", "Nurse"] })).toBe(32);
  expect(estimateSeconds({ ...f, remote: "only" })).toBe(8);
  expect([durationText(16), durationText(240)]).toEqual(["about 16 seconds", "about 4 minutes"]);
});

it("describes where a search looked", () => {
  const f = { ...BLANK, cities: ["Chicago, IL", "Madison, WI"] };
  expect(placesText(f)).toBe("within 25 miles of Chicago, IL and Madison, WI, plus remote");
  expect(placesText({ ...f, remote: "only" })).toBe("remote only");
});

it("reads cities however they're typed", () => {
  const found = ["Chicago, IL", "Chicago Heights, IL"];
  expect(["chicago", "chicago il", "Chicago,IL", "Tiny Town, wi", "chic"].map((t) => parseCity(t, found)))
    .toEqual(["Chicago, IL", "Chicago, IL", "Chicago, IL", "Tiny Town, WI", null]);
});

it("turns rough markdown into plain blocks", () => {
  expect(parseDescription("**About us**\n\nWe do R\\&D &amp; more.\n\n* 3\\+ years\n* **SQL** skills\n-----\n<script>x</script>")).toEqual([
    { kind: "heading", lines: ["About us"] },
    { kind: "text", lines: ["We do R&D & more."] },
    { kind: "list", lines: ["3+ years", "SQL skills"] },
    { kind: "text", lines: ["<script>x</script>"] },
  ]);
});

it("offers only resume details the profile doesn't already say", () => {
  const have = { first_name: "Jo", email: "" } as Profile;
  expect(newDetails(have, { first_name: "Jo", email: "jo@example.com" })).toEqual({ email: "jo@example.com" });
  expect(newDetails(have, { first_name: "Jo" })).toBeNull();
});

it("drops entries that were never filled in", () => {
  const p = { work: [], education: [{ school: " " }, { school: "State" }], answers: [{ question: "", answer: "" }] } as unknown as Profile;
  expect(tidyProfile(p)).toEqual({ work: [], education: [{ school: "State" }], answers: [] });
});

it("groups saved answers and skips blanks", () => {
  const p = { first_name: "Jo", last_name: "Lee", phone: "", work_authorized: "Yes", needs_sponsorship: "Yes", skills: " ",
    answers: [{ question: "Why?", answer: "Because" }], work: [{ title: "Analyst", employer: "Acme" }], education: [] };
  const blank = Object.fromEntries(["preferred_name", "email", "street", "city", "state", "zip", "country", "linkedin", "github", "website",
    "start_date", "pay", "heard_about", "relocate", "travel", "cover_letter"].map((k) => [k, ""]));
  const work = { location: "", start: "", end: "", description: "" };
  expect(kitGroups({ ...blank, ...p, work: [{ ...p.work[0], ...work }] } as unknown as Profile)).toEqual([
    { title: "Contact details", rows: [["Full name", "Jo Lee"], ["First name", "Jo"], ["Last name", "Lee"]] },
    { title: "Common questions", rows: [["Authorized to work in the US?", "Yes"], ["Need visa sponsorship, now or later?", "Yes"]] },
    { title: "Your own answers", rows: [["Why?", "Because"]] },
    { title: "Work history 1", rows: [["Job title", "Analyst"], ["Employer", "Acme"]] },
  ]);
  expect(dateText("2026-12-01")).toBe("December 1, 2026");
});

it("adds jobs from a resume, and updates one already saved", () => {
  const job = (part: Partial<Work>): Work => ({ employer: "", title: "", location: "", start: "", end: "", current: false, description: "", ...part });
  const saved = [job({ employer: "Acme, Inc.", title: "Analyst", start: "06/2023", current: true, description: "My words" }), job({ employer: "Shop", title: "Cashier", start: "2019", end: "2021" })];
  const found = [job({ employer: "Beta", title: "Engineer", start: "01/2026", current: true }), job({ employer: "Acme Inc", title: "analyst", start: "06/2023", end: "12/2025", description: "Theirs" }), { ...saved[1] }];
  const fresh = matchJobs(saved, found);
  expect(fresh.map((f) => f.at)).toEqual([-1, 0]);        // the unchanged job isn't offered
  const next = addJobs(saved, fresh);
  expect(next.map((w) => [w.employer, w.end, w.current])).toEqual([["Beta", "", true], ["Acme, Inc.", "12/2025", false], ["Shop", "2021", false]]);
  expect(next[1].description).toBe("My words");
  expect(matchJobs(next, found)).toEqual([]);
  expect(newDetails({ work: next } as Profile, { work: found })).toBeNull();
  expect(jobDates(next[0])).toBe("01/2026 to now");
});

it("keeps unsaved edits when the extension adds answers", () => {
  const p = (part: object) => ({ phone: "", pay: "", work: [], education: [], answers: [], ...part }) as unknown as Profile;
  const a = (question: string, answer: string) => ({ question, answer });
  const before = p({ answers: [a("A", "1"), a("B", "2")] }), now = p({ phone: "555", answers: [a("A", "1"), a("B", "new"), a("C", "3")] });
  expect(mergeSaved(before, before, now)).toEqual(now);        // nothing being edited
  expect(mergeSaved({ ...before, pay: "$1" }, before, now)).toEqual({ ...now, pay: "$1" });
  expect(mergeSaved({ ...before, answers: [a("B", "2"), a("D", "4")] }, before, now).answers).toEqual([a("B", "new"), a("D", "4"), a("C", "3")]);
  expect(mergeSaved({ ...before, answers: [a("A", "1"), a("B", "mine")] }, before, now).answers).toEqual([a("A", "1"), a("B", "mine"), a("C", "3")]);
});

it("knows who has a graduate degree and which jobs need one", () => {
  const has = (...degrees: string[]) => hasGraduateDegree({ education: degrees.map((degree) => ({ degree })) } as unknown as Profile);
  for (const d of ["Master of Science", "Master's", "Masters in Data", "M.S.", "MS", "MBA", "Ph.D.", "PhD", "Doctorate", "J.D."]) expect(has("BS", d), d).toBe(true);
  for (const d of ["", "Bachelor of Science", "B.S.", "BS in Management", "BA", "Associate of Arts", "High school diploma"]) expect(has(d), d).toBe(false);
  expect(["", "Bachelor's", "Master's", "Doctorate"].map((degree) => needsGraduateDegree(job({ degree: degree as Job["degree"] })))).toEqual([false, false, true, true]);
});

it("says what an import did", () => {
  const text = (added: number, already = 0, matched = 0, maybe = 0) => importedText({ added, already, matched, maybe });
  expect(text(45, 3)).toBe("Added 45 jobs. 3 were already in your list.");
  expect(text(1, 1, 1, 1)).toBe("Added 1 job. 1 was already in your list. In your saved results, 1 job is now marked as applied and 1 job might be one you applied to.");
  expect(text(0, 2)).toBe("Nothing new to add. 2 were already in your list.");
  expect(text(5, 0, 0, 2)).toBe("Added 5 jobs. In your saved results, 2 jobs might be ones you applied to.");
});
