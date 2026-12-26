import { describe, expect, it } from "vitest";
import { BLANK, estimateSeconds, filterJobs, parseDescription, postedText, sortJobs } from "./logic";
import type { Job } from "./types";

const job = (over: Partial<Job>): Job => ({
  id: "x", match: 90, title: "Data Analyst", marks: [], company: "Acme", location: "Chicago, IL", level: "Entry",
  level_reason: "", experience: "Not listed", pay: "", pay_sort: null, date_posted: null, date_collected: null,
  source: "Indeed", description: "", link: "", ...over,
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
});

it("describes dates", () => {
  const today = new Date(2026, 11, 26, 23, 50);
  expect(["2026-12-26", "2026-12-25", "2026-12-20", null].map((d) => postedText(d, today)))
    .toEqual(["Today", "Yesterday", "6 days ago", "Not listed"]);
});

it("estimates time from places and sites", () => {
  expect(estimateSeconds({ ...BLANK, cities: ["Chicago, IL"] })).toBe(16);
  expect(estimateSeconds({ ...BLANK, remote: "only", cities: ["Chicago, IL"] })).toBe(8);
});

it("turns rough markdown into plain blocks", () => {
  expect(parseDescription("**About us**\n\nWe do R\\&D &amp; more.\n\n* 3\\+ years\n* **SQL** skills\n-----\n<script>x</script>")).toEqual([
    { kind: "heading", lines: ["About us"] },
    { kind: "text", lines: ["We do R&D & more."] },
    { kind: "list", lines: ["3+ years", "SQL skills"] },
    { kind: "text", lines: ["<script>x</script>"] },
  ]);
});
