import { useState } from "react";
import { ConfirmButton } from "./ConfirmButton";
import { LinkIcon } from "./icons";
import { dateText } from "./logic";
import { NotesBox } from "./NotesBox";
import type { Application, Tracking } from "./types";

export function ApplicationsPage({ applications, track }: { applications: Application[]; track: Tracking }) {
  const [error, setError] = useState("");
  const n = applications.length;
  return (
    <div className="applications">
      <h1 tabIndex={-1}>{n ? `${n} ${n === 1 ? "application" : "applications"}` : "Applications"}</h1>
      <p className="lead">Every job you've marked as applied, newest first.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {n === 0 ? (
        <div className="empty">
          <h2>No applications yet</h2>
          <p>Open a job from your results. Once you've applied, here or on another site, choose Mark as applied and it's added to this list.</p>
          <a className="button primary" href="#/">Find jobs</a>
        </div>
      ) : (
        <ul>
          {applications.map((a) => (
            <li className="card" key={a.id}>
              <div>
                <h2>{a.link ? <a href={a.link} target="_blank" rel="noopener noreferrer">{a.title}<LinkIcon /><span className="sr">(opens in your browser)</span></a> : a.title}</h2>
                <p>{[a.company, a.location].filter(Boolean).join(", ")}</p>
                <p className="hint">Applied {dateText(a.applied_on)}, found on {a.source}</p>
              </div>
              <NotesBox value={a.notes} onSave={(notes) => track.notes(a.id, notes)} />
              <ConfirmButton question="Remove this application and its notes?" confirm="Remove it" onConfirm={() => track.remove(a.id).catch((e: Error) => setError(e.message))}>Remove</ConfirmButton>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
