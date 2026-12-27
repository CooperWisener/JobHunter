import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { ConfirmButton } from "./ConfirmButton";
import { ImportPanel } from "./ImportPanel";
import { LinkIcon, UploadIcon } from "./icons";
import { dateText, importedText } from "./logic";
import { NotesBox } from "./NotesBox";
import type { Application, ImportResult, ReadFile, Tracking } from "./types";

export function ApplicationsPage({ applications, track }: { applications: Application[]; track: Tracking }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [importing, setImporting] = useState<{ file: File; first: ReadFile } | null>(null);
  const [done, setDone] = useState<ImportResult | null>(null);
  const picker = useRef<HTMLInputElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const back = useRef(false);
  const n = applications.length;

  useEffect(() => { if (!importing && back.current) { back.current = false; heading.current?.focus(); } }, [importing]);

  async function read(file: File) {
    setBusy(true); setError(""); setDone(null);
    try { setImporting({ file, first: await api.readFile(file, {}) }); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }

  async function finish(result: ImportResult | null) {
    back.current = true;
    setImporting(null); setDone(result);
    if (result) await track.reload(result.applications).catch(() => {});
  }

  async function undo() {
    try { await track.reload(await api.undoImport(done!.batch!)); setDone(null); heading.current?.focus(); }
    catch (e) { setError((e as Error).message); }
  }

  if (importing) return <ImportPanel {...importing} onDone={finish} />;
  const importButton = <button type="button" className="button" disabled={busy} onClick={() => picker.current?.click()}><UploadIcon />{busy ? "Reading" : "Import from a file"}</button>;
  return (
    <div className="applications">
      <input ref={picker} type="file" hidden accept=".csv,.tsv,.txt,.xlsx" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void read(f); }} />
      <header className="applications-head">
        <div>
          <h1 ref={heading} tabIndex={-1}>{n ? `${n.toLocaleString()} ${n === 1 ? "application" : "applications"}` : "Applications"}</h1>
          <p className="lead">Every job you've applied to, newest first.</p>
        </div>
        {n > 0 && importButton}
      </header>
      {error && <p className="error" role="alert">{error}</p>}
      {done && (
        <div className="note undo" role="status">
          <span>{importedText(done)}</span>
          {done.batch && <button type="button" className="button plain" onClick={undo}>Undo import</button>}
        </div>
      )}
      {n === 0 ? (
        <div className="empty">
          <h2>No applications yet</h2>
          <p>Open a job from your results. Once you've applied, here or on another site, choose Mark as applied and it's added to this list.</p>
          <p>Already keeping track somewhere else? Import a CSV or Excel file, with the columns in any order.</p>
          <div className="buttons"><a className="button primary" href="#/">Find jobs</a>{importButton}</div>
        </div>
      ) : (
        <ul>
          {applications.map((a) => {
            const title = a.title || "Job title not given";
            return (
              <li className="card" key={a.id}>
                <div>
                  <h2>{a.link ? <a href={a.link} target="_blank" rel="noopener noreferrer">{title}<LinkIcon /><span className="sr">(opens in your browser)</span></a> : title}</h2>
                  <p>{[a.company, a.location].filter(Boolean).join(", ")}</p>
                  <p className="hint">{a.applied_on ? `Applied ${dateText(a.applied_on)}` : "Applied, no date given"}{a.source && `, found on ${a.source}`}</p>
                </div>
                <NotesBox value={a.notes} onSave={(notes) => track.notes(a.id, notes)} />
                <ConfirmButton question="Remove this application and its notes?" confirm="Remove it" onConfirm={() => track.remove(a.id).catch((e: Error) => setError(e.message))}>Remove</ConfirmButton>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
