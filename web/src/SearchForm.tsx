import type { ReactNode } from "react";
import { CityInput } from "./CityInput";
import { estimateSeconds } from "./logic";
import type { Level, Saved, SearchForm as Form, Site } from "./types";

interface Props {
  form: Form;
  onChange: (form: Form) => void;
  onSearch: () => void;
  busy: boolean;
  error: string;
  saved: Saved[];
  onSave: () => void;
  onUnsave: (id: number) => void;
}

const LEVELS: [Level, string][] = [["entry", "Entry"], ["mid", "Mid"], ["senior", "Senior"]];
const SITES: [Site, string][] = [["indeed", "Indeed"], ["glassdoor", "Glassdoor"], ["linkedin", "LinkedIn"]];
const toggle = <T,>(list: T[], item: T) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);

export function SearchForm({ form, onChange, onSearch, busy, error, saved, onSave, onUnsave }: Props) {
  const set = (part: Partial<Form>) => onChange({ ...form, ...part });
  const title = form.title.trim();
  const mine = saved.find((s) => s.title.toLowerCase() === title.toLowerCase());
  const changed = mine && JSON.stringify({ ...mine.request, title: "" }) !== JSON.stringify({ ...form, title: "" });
  const seconds = estimateSeconds(form);

  return (
    <form className="search" onSubmit={(e) => { e.preventDefault(); onSearch(); }}>
      <div className="sentence">
        <span>Find</span>
        <span className="title-field">
          <input id="title" className="blank" type="text" required minLength={2} maxLength={80} autoComplete="off"
            autoFocus placeholder="any job title" aria-label="Job title"
            value={form.title} onChange={(e) => set({ title: e.target.value })} />
          {title.length > 1 && (
            <button type="button" className="star" aria-pressed={!!mine}
              aria-label={mine ? `Remove ${title} from saved searches` : `Save ${title} with these filters`}
              title={mine ? "Saved. Click to remove." : "Save this title and its filters"}
              onClick={() => (mine ? onUnsave(mine.id) : onSave())}>
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m12 3 2.7 5.8 6.3.8-4.6 4.4 1.2 6.3L12 17.2l-5.6 3.1L7.6 14 3 9.6l6.3-.8z" /></svg>
            </button>
          )}
        </span>
        {form.remote === "only" ? <span>jobs,</span> : (
          <>
            <span>jobs within</span>
            <select className="blank" aria-label="Distance" value={form.radius} onChange={(e) => set({ radius: +e.target.value })}>
              {[5, 10, 25, 50, 100].map((r) => <option key={r} value={r}>{r} miles</option>)}
            </select>
            <span>of</span>
            <CityInput cities={form.cities} onChange={(cities) => set({ cities })} />
          </>
        )}
        <select className="blank" aria-label="Remote jobs" value={form.remote}
          onChange={(e) => set({ remote: e.target.value as Form["remote"] })}>
          <option value="yes">plus remote jobs</option>
          <option value="no">without remote jobs</option>
          <option value="only">remote only</option>
        </select>
      </div>

      {saved.length > 0 && (
        <div className="saved" role="group" aria-label="Saved searches">
          <span>Saved</span>
          {saved.map((s) => (
            <span className="chip" key={s.id}>
              <button type="button" onClick={() => onChange(s.request)}>{s.title}</button>
              <button type="button" className="remove" aria-label={`Remove ${s.title} from saved searches`} onClick={() => onUnsave(s.id)}>×</button>
            </span>
          ))}
          {changed && <button type="button" className="link" onClick={onSave}>Update filters saved for {mine.title}</button>}
        </div>
      )}

      <div className="filters">
        <fieldset>
          <legend>Experience level</legend>
          {LEVELS.map(([id, name]) => (
            <Check key={id} checked={form.levels.includes(id)} onChange={() => set({ levels: toggle(form.levels, id) })}>{name}</Check>
          ))}
          <Check checked={form.include_unclear} onChange={() => set({ include_unclear: !form.include_unclear })}>Jobs that don't say</Check>
        </fieldset>
        <fieldset>
          <legend>Where to look</legend>
          {SITES.map(([id, name]) => (
            <Check key={id} checked={form.sites.includes(id)} onChange={() => set({ sites: toggle(form.sites, id) })}>
              {name}{id === "linkedin" && <small> slower, often blocked</small>}
            </Check>
          ))}
        </fieldset>
        <label>Posted
          <select value={form.posted_within_days} onChange={(e) => set({ posted_within_days: +e.target.value })}>
            <option value={1}>In the last day</option><option value={3}>In the last 3 days</option>
            <option value={7}>In the last week</option><option value={14}>In the last 2 weeks</option>
            <option value={30}>In the last month</option>
          </select>
        </label>
        <label>Job type
          <select value={form.job_type ?? ""} onChange={(e) => set({ job_type: (e.target.value || null) as Form["job_type"] })}>
            <option value="">Any type</option><option value="fulltime">Full-time</option><option value="parttime">Part-time</option>
            <option value="contract">Contract</option><option value="temporary">Temporary</option><option value="internship">Internship</option>
          </select>
        </label>
        <label>Lowest yearly pay
          <span className="money"><input type="number" inputMode="numeric" min={0} max={1000000} step={1000} placeholder="Any"
            value={form.min_salary ?? ""} onChange={(e) => set({ min_salary: e.target.value ? Math.round(+e.target.value) : null })} /></span>
          <small>Jobs with no listed pay still show</small>
        </label>
        <label>Match
          <select value={form.closeness} onChange={(e) => set({ closeness: e.target.value as Form["closeness"] })}>
            <option value="close">This title only</option><option value="similar">Similar titles</option><option value="broad">Loosely related titles</option>
          </select>
        </label>
        <label>Skip titles containing
          <WordsInput words={form.exclude_words} onChange={(exclude_words) => set({ exclude_words })} />
          <small>Separate words with commas</small>
        </label>
      </div>

      <div className="go">
        <button type="submit" className="primary" disabled={busy}>{busy ? "Searching" : "Search"}</button>
        {error ? <p className="error" role="alert">{error}</p>
          : !busy && seconds > 0 && <p className="hint">Usually takes about {seconds} seconds</p>}
      </div>
    </form>
  );
}

function Check({ checked, onChange, children }: { checked: boolean; onChange: () => void; children: ReactNode }) {
  return <label className="check"><input type="checkbox" checked={checked} onChange={onChange} /><span>{children}</span></label>;
}

/** Keeps what you type as is (trailing commas too) and passes on the finished words. */
function WordsInput({ words, onChange }: { words: string[]; onChange: (w: string[]) => void }) {
  const split = (s: string) => s.split(",").map((w) => w.trim()).filter(Boolean);
  return <input key={words.join("|") === "" ? "empty" : "filled"} type="text" placeholder="travel, night shift" defaultValue={words.join(", ")}
    onBlur={(e) => onChange(split(e.target.value))} />;
}
