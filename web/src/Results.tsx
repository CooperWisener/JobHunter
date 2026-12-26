import { Fragment, useMemo, useState, type ReactNode } from "react";
import { api } from "./api";
import { filterJobs, parseDescription, postedText, sortJobs, startsDescending, type Sort, type SortKey } from "./logic";
import type { Finished, Job } from "./types";

const COLUMNS: [SortKey, string][] = [
  ["match", "Match"], ["title", "Job title"], ["company", "Company"], ["location", "Location"], ["level", "Level"],
  ["experience", "Experience"], ["pay_sort", "Yearly pay"], ["date_posted", "Posted"], ["source", "Found on"],
];
const plural = (n: number, word: string) => `${n.toLocaleString()} ${word}${n === 1 ? "" : "s"}`;
const siteName = (s: string) => ({ indeed: "Indeed", glassdoor: "Glassdoor", linkedin: "LinkedIn" })[s] ?? s;

export function Results({ search }: { search: Finished }) {
  const [sort, setSort] = useState<Sort>({ key: "match", desc: true });
  const [text, setText] = useState("");
  const [level, setLevel] = useState("");
  const [openId, setOpenId] = useState<string | null>(null);

  const levels = useMemo(() => [...new Set(search.jobs.map((j) => j.level))].sort(), [search]);
  const shown = useMemo(() => sortJobs(filterJobs(search.jobs, text, level), sort), [search, text, level, sort]);
  const hidden = Object.entries(search.hidden).sort((a, b) => b[1] - a[1]);
  const corrected = search.searched.toLowerCase() !== search.request.title.toLowerCase();

  function sortBy(key: SortKey) {
    setSort((s) => (s.key === key ? { key, desc: !s.desc } : { key, desc: startsDescending(key) }));
  }

  return (
    <section className="results" aria-labelledby="results-heading">
      <header className="results-head">
        <div>
          <h2 id="results-heading" tabIndex={-1}>{plural(search.count, "job")} for {search.searched}</h2>
          {corrected && <p>We fixed the spelling of “{search.request.title}”.</p>}
          {search.status === "cancelled" && <p>You cancelled this search, so it may be missing jobs.</p>}
          {Object.entries(search.problems).map(([site, what]) => (
            <p className="problem" key={site}>{siteName(site)} {what}, so some of its jobs may be missing.</p>
          ))}
          {hidden.length > 0 && (
            <details className="left-out">
              <summary>{plural(search.found, "listing")} checked, {(search.found - search.count).toLocaleString()} left out</summary>
              <ul>{hidden.map(([why, n]) => <li key={why}><b>{n}</b> {why}</li>)}</ul>
            </details>
          )}
        </div>
        {search.count > 0 && <Downloads search={search} shown={shown} all={sortJobs(search.jobs, sort)} filtered={shown.length !== search.count} />}
      </header>

      {search.count === 0 ? (
        <div className="empty">
          <p>No jobs fit this search. These changes usually help:</p>
          <ul>
            <li>Look further back, or widen the distance</li>
            <li>Tick more experience levels</li>
            <li>Set Match to “Loosely related titles”</li>
          </ul>
        </div>
      ) : (
        <>
          <div className="narrow">
            <label>Filter these jobs
              <input type="search" value={text} placeholder="Title, company or city" onChange={(e) => setText(e.target.value)} />
            </label>
            <label>Level
              <select value={level} onChange={(e) => setLevel(e.target.value)}>
                <option value="">All levels</option>
                {levels.map((l) => <option key={l}>{l}</option>)}
              </select>
            </label>
            <label className="phone-sort">Sort by
              <select value={sort.key} onChange={(e) => { const key = e.target.value as SortKey; setSort({ key, desc: startsDescending(key) }); }}>
                {COLUMNS.map(([key, name]) => <option key={key} value={key}>{name}</option>)}
              </select>
            </label>
            <p role="status">{shown.length !== search.count && `Showing ${shown.length} of ${search.count}`}</p>
          </div>

          {shown.length === 0 ? <p className="empty">No jobs match that filter. Clear it to see all {search.count}.</p> : (
            <div className="table-wrap">
              {/* Explicit roles keep this a table for screen readers when the phone layout changes its display. */}
              <table role="table">
                <thead role="rowgroup">
                  <tr role="row">
                    {COLUMNS.map(([key, name]) => (
                      <th key={key} role="columnheader" scope="col" className={`c-${key}`}
                        aria-sort={sort.key === key ? (sort.desc ? "descending" : "ascending") : undefined}>
                        <button type="button" onClick={() => sortBy(key)}>{name}<i aria-hidden="true" /></button>
                      </th>
                    ))}
                    <th role="columnheader" scope="col" className="c-apply"><span className="sr">Apply</span></th>
                  </tr>
                </thead>
                <tbody role="rowgroup">
                  {shown.map((j) => <JobRow key={j.id} job={j} open={openId === j.id} onToggle={() => setOpenId(openId === j.id ? null : j.id)} />)}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </section>
  );
}

function JobRow({ job: j, open, onToggle }: { job: Job; open: boolean; onToggle: () => void }) {
  return (
    <Fragment>
      <tr role="row" className={open ? "job open" : "job"}>
        <td role="cell" className="c-match">{j.match}%</td>
        <td role="cell" className="c-title">
          <button type="button" aria-expanded={open} onClick={onToggle}><Marked text={j.title} marks={j.marks} /></button>
        </td>
        <td role="cell" className="c-company">{j.company}</td>
        <td role="cell" className="c-location">{j.location}</td>
        <td role="cell" className="c-level">{j.level}</td>
        <td role="cell" className={j.experience === "Not listed" ? "c-experience quiet" : "c-experience"}>{j.experience}</td>
        <td role="cell" className={j.pay ? "c-pay_sort" : "c-pay_sort quiet"}>{j.pay || "Not listed"}</td>
        <td role="cell" className="c-date_posted">{postedText(j.date_posted)}</td>
        <td role="cell" className="c-source">{j.source}</td>
        <td role="cell" className="c-apply">
          {j.link && <a href={j.link} target="_blank" rel="noopener noreferrer" aria-label={`Apply for ${j.title} at ${j.company} (opens a new tab)`}>Apply</a>}
        </td>
      </tr>
      {open && (
        <tr role="row" className="detail">
          <td role="cell" colSpan={COLUMNS.length + 1}>
            <dl>
              <div><dt>Why {j.level}</dt><dd>{j.level_reason}</dd></div>
              <div><dt>Posted</dt><dd>{j.date_posted ?? "Not listed"}</dd></div>
              <div><dt>Collected</dt><dd>{j.date_collected}</dd></div>
            </dl>
            <div className="description">
              {j.description ? <Description text={j.description} /> : <p>The site didn't share a description. Open the listing to read it.</p>}
            </div>
          </td>
        </tr>
      )}
    </Fragment>
  );
}

/** The highlighter: marks the words that matched the search. */
function Marked({ text, marks }: { text: string; marks: Job["marks"] }) {
  const out: ReactNode[] = [];
  let at = 0;
  for (const [a, b] of marks) {
    out.push(text.slice(at, a), <mark key={a}>{text.slice(a, b)}</mark>);
    at = b;
  }
  return <>{out}{text.slice(at)}</>;
}

function Description({ text }: { text: string }) {
  return parseDescription(text).map((b, i) =>
    b.kind === "heading" ? <h3 key={i}>{b.lines[0]}</h3>
      : b.kind === "list" ? <ul key={i}>{b.lines.map((l, n) => <li key={n}>{l}</li>)}</ul>
        : <p key={i}>{b.lines.join(" ")}</p>);
}

function Downloads({ search, shown, all, filtered }: { search: Finished; shown: Job[]; all: Job[]; filtered: boolean }) {
  const [only, setOnly] = useState(true);
  const [note, setNote] = useState("");
  const [failed, setFailed] = useState(false);
  // Always send the ids, so the file is in the order on screen.
  const ids = (filtered && !only ? all : shown).map((j) => j.id);

  async function get(format: "xlsx" | "csv") {
    try {
      const name = await api.download(search.id, format, ids);
      setFailed(false);
      setNote(`Downloaded ${name}`);
    } catch (e) {
      setFailed(true);
      setNote((e as Error).message);
    }
  }

  return (
    <div className="downloads">
      <div className="buttons">
        <button type="button" className="secondary" disabled={!ids.length} onClick={() => get("xlsx")}>Download Excel</button>
        <button type="button" className="secondary" disabled={!ids.length} onClick={() => get("csv")}>Download CSV</button>
      </div>
      {filtered && (
        <label className="check"><input type="checkbox" checked={only} onChange={() => setOnly(!only)} />
          <span>Only the {shown.length} showing</span></label>
      )}
      <p role="status" className={failed ? "error" : "hint"}>{note}</p>
      <details>
        <summary>Open in Google Sheets</summary>
        <ol>
          <li>Download the Excel file.</li>
          <li>Open a <a href="https://sheets.new" target="_blank" rel="noopener noreferrer">new Google Sheet</a>.</li>
          <li>Choose File, then Import, then Upload, and add the file.</li>
        </ol>
      </details>
    </div>
  );
}
