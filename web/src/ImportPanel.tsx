import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "./api";
import { listText, shortDate } from "./logic";
import type { ImportField, ImportResult, ReadFile } from "./types";

const FIELDS: [ImportField, string][] = [
  ["title", "Job title"], ["company", "Company"], ["location", "Location"], ["link", "Link"], ["applied_on", "Date applied"],
  ["status", "Status, or applied yes/no"], ["notes", "Notes"],
];
const FEW = 100;
const jobs = (n: number) => `${n.toLocaleString()} ${n === 1 ? "job" : "jobs"}`;

interface Props { file: File; first: ReadFile; onDone: (result: ImportResult | null) => void }

/** What was found in a file. Nothing is saved until the person has looked it over. */
export function ImportPanel({ file, first, onDone }: Props) {
  const [read, setRead] = useState(first);
  const [mine, setMine] = useState<Partial<Record<ImportField, number | null>>>({}); // columns the person chose themselves
  const [ticked, setTicked] = useState(() => new Set(first.jobs.flatMap((j, i) => (j.sent ? [i] : []))));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [all, setAll] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);

  const unsent = useMemo(() => read.jobs.filter((j) => !j.sent).length, [read]);
  const total = read.jobs.length;

  async function choose(field: ImportField, value: string) {
    const next = { ...mine, [field]: value === "" ? null : Number(value) };
    // A column can only be one thing, so taking it from another field frees that field.
    for (const f of Object.keys(next) as ImportField[]) if (f !== field && next[f] !== null && next[f] === next[field]) next[f] = null;
    setBusy(true); setError("");
    try {
      const got = await api.readFile(file, next);
      setMine(next); setRead(got); setTicked(new Set(got.jobs.flatMap((j, i) => (j.sent ? [i] : []))));
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }

  async function save() {
    setBusy(true); setError("");
    try {
      onDone(await api.importJobs(read.jobs.filter((_, i) => ticked.has(i)).map(({ sent: _, ...job }) => job)));
    } catch (e) { setError((e as Error).message); setBusy(false); }
  }

  const toggle = (i: number) => setTicked((old) => { const next = new Set(old); if (!next.delete(i)) next.add(i); return next; });

  return (
    <section className="import" aria-labelledby="import-title">
      <h1 id="import-title" ref={heading} tabIndex={-1}>{total ? `${jobs(total)} in ${file.name}` : `No jobs found in ${file.name}`}</h1>
      <p className="lead">{total ? "Check that they were read correctly. Nothing is saved until you import them." : "Choose which column holds the job title or the company."}</p>

      <div className="card">
        <h2>Which column is which</h2>
        <p className="hint">These were worked out from your file. Change any that are wrong.</p>
        <div className="import-fields">
          {FIELDS.map(([field, label]) => (
            <label className="field" key={field}><span className="label">{label}</span>
              <select value={read.chosen[field] ?? ""} disabled={busy} onChange={(e) => choose(field, e.target.value)}>
                <option value="">{field === "location" && read.chosen.city != null ? "City and state columns" : "Not in this file"}</option>
                {read.columns.map((c) => <option key={c.index} value={c.index}>{c.name}{c.example && ` (${c.example.length > 28 ? `${c.example.slice(0, 27)}…` : c.example})`}</option>)}
              </select></label>
          ))}
        </div>
      </div>

      {unsent > 0 && <p className="note">{jobs(unsent)} {unsent === 1 ? "isn't" : "aren't"} ticked, because your file says you haven't applied yet. Tick any you have.</p>}
      {read.private.length > 0 && <p className="note">Left out to protect your privacy: {listText(read.private)}.</p>}
      {read.unread > 0 && total > 0 && <p className="hint">{read.unread.toLocaleString()} {read.unread === 1 ? "row was" : "rows were"} skipped, with no job title or company.</p>}
      {read.too_many && <p className="note warn">Only the first 5,000 rows were read. Split the file to import the rest.</p>}

      {total > 0 && (
        <div className="table-wrap import-table">
          <table>
            <thead><tr>
              <th scope="col"><input type="checkbox" aria-label="Tick every job" checked={ticked.size === total} ref={(el) => { if (el) el.indeterminate = ticked.size > 0 && ticked.size < total; }}
                onChange={() => setTicked(ticked.size === total ? new Set() : new Set(read.jobs.keys()))} /></th>
              <th scope="col">Job</th><th scope="col">Location</th><th scope="col">Applied</th><th scope="col">Notes</th>
            </tr></thead>
            <tbody>
              {(all ? read.jobs : read.jobs.slice(0, FEW)).map((j, i) => (
                <tr key={i} onClick={() => toggle(i)}>
                  <td><input type="checkbox" checked={ticked.has(i)} aria-label={`Import ${[j.title, j.company].filter(Boolean).join(" at ")}`} onClick={(e) => e.stopPropagation()} onChange={() => toggle(i)} /></td>
                  <td><b>{j.title || "No job title"}</b><span className="sub">{j.company || "No company"}{j.link && ", has a link"}</span></td>
                  <td>{j.location || <span className="sub">Not given</span>}</td>
                  <td>{j.applied_on ? shortDate(j.applied_on) : <span className="sub">No date</span>}</td>
                  <td className="import-notes">{j.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {!all && total > FEW && <button type="button" className="button plain" onClick={() => setAll(true)}>Show all {jobs(total)}</button>}

      <div className="savebar">
        {error ? <p className="error" role="alert">{error}</p> : <p className="hint" role="status">{busy ? "Working" : "Jobs already in your list won't be added twice."}</p>}
        <div className="buttons">
          <button type="button" className="button" onClick={() => onDone(null)}>Cancel</button>
          <button type="button" className="button primary" disabled={busy || !ticked.size} onClick={save}>{ticked.size ? `Import ${jobs(ticked.size)}` : "Import"}</button>
        </div>
      </div>
    </section>
  );
}
