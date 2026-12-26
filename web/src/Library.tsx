import { TrashIcon } from "./icons";
import { listText, placesText } from "./logic";
import type { Saved, Summary } from "./types";

interface Props {
  saved: Saved[];
  recent: Summary[];
  busy: boolean;
  onUse: (saved: Saved) => void;
  onRemove: (id: number) => void;
  onOpen: (id: string) => void;
}

/** Saved searches (fill in the form again) and recent ones (show their results again). */
export function Library({ saved, recent, busy, onUse, onRemove, onOpen }: Props) {
  return (
    <div className="library">
      <section>
        <h2>Saved searches</h2>
        {saved.length === 0 ? <p className="hint">Fill in a search and choose Save to keep it here.</p> : (
          <ul>
            {saved.map((s) => (
              <li key={s.id}>
                <button type="button" className="entry" onClick={() => onUse(s)}>
                  <b>{listText(s.request.titles)}</b><span>{placesText(s.request)}</span>
                </button>
                <button type="button" className="icon-button" aria-label={`Delete saved search for ${listText(s.request.titles)}`} title="Delete" onClick={() => onRemove(s.id)}><TrashIcon /></button>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section>
        <h2>Recent results</h2>
        {recent.length === 0 ? <p className="hint">Your last 20 searches will show up here.</p> : (
          <ul>
            {recent.map((r) => (
              <li key={r.id}>
                <button type="button" className="entry" disabled={busy} onClick={() => onOpen(r.id)}>
                  <b>{listText(r.searched)}</b>
                  <span>{placesText(r.request)}</span>
                  <span>{r.count} {r.count === 1 ? "job" : "jobs"} on {new Date(r.finished_at).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
