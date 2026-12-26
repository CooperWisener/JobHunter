import { useRef, type FormEvent, type ReactNode } from "react";
import { api } from "./api";
import { SaveIcon, SearchIcon } from "./icons";
import { durationText, estimateSeconds, MAX_CITIES, MAX_TITLES, parseCity, searchesPerSite } from "./logic";
import { TokenInput } from "./TokenInput";
import type { Level, SearchForm as Form, Site } from "./types";

export type FormErrors = Partial<Record<"titles" | "cities" | "levels" | "sites" | "form", string>>;

interface Props {
  form: Form;
  errors: FormErrors;
  busy: boolean;
  saved: boolean;
  pastTitles: string[];
  onChange: (part: Partial<Form>) => void;
  onSearch: () => void;
  onSave: () => void;
}

const LEVELS: [Level, string][] = [["entry", "Entry"], ["mid", "Mid"], ["senior", "Senior"]];
const SITES: [Site, string][] = [["indeed", "Indeed"], ["glassdoor", "Glassdoor"], ["linkedin", "LinkedIn"]];
const LINKEDIN_COMFORT = 10; // it usually starts blocking after about this many searches
const toggle = <T,>(list: T[], item: T) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);

export function SearchForm({ form, errors, busy, saved, pastTitles, onChange, onSearch, onSave }: Props) {
  const ref = useRef<HTMLFormElement>(null);
  const seconds = estimateSeconds(form);
  const each = searchesPerSite(form);
  const remoteOnly = form.remote === "only";

  /** Finish whatever is still being typed, then go if every box is fine. */
  function finishThen(action: () => void) {
    const el = document.activeElement;
    if (el instanceof HTMLInputElement && ref.current?.contains(el)) el.blur();
    const bad = ref.current?.querySelector<HTMLInputElement>("input:invalid");
    if (!bad) return action();
    bad.focus();
    if (bad.type === "number") bad.reportValidity();
  }

  // Keeping focus in the box until the click lands stops the page shifting under the pointer.
  const holdFocus = (e: { preventDefault: () => void }) => e.preventDefault();

  return (
    <form ref={ref} className="search" noValidate aria-label="Job search" onSubmit={(e: FormEvent) => { e.preventDefault(); finishThen(onSearch); }}>
      <div className="search-fields">
        <TokenInput id="titles" label="Job titles" values={form.titles} max={MAX_TITLES} placeholder="Data Analyst" error={errors.titles}
          hint={`Press Enter after each one, up to ${MAX_TITLES}`} separator={/[,;]/}
          parse={(t) => (/[a-z]{2}/i.test(t) && t.trim().length <= 80 ? t.trim().replace(/\s+/g, " ") : null)}
          invalid="Type a job title, such as Data Analyst."
          suggest={(q) => pastTitles.filter((t) => t.toLowerCase().includes(q.trim().toLowerCase())).slice(0, 6)}
          onChange={(titles) => onChange({ titles })} />

        <TokenInput id="cities" label="Cities" values={form.cities} max={MAX_CITIES} placeholder="Chicago, IL" error={errors.cities}
          hint={remoteOnly ? "Not used for remote jobs only" : `Pick from the list as you type, up to ${MAX_CITIES}`} disabled={remoteOnly}
          separator={/[;]/} parse={parseCity} pickFirst suggest={api.cities}
          invalid="Pick a city from the list, or type it like Chicago, IL." onChange={(cities) => onChange({ cities })} />

        <div className="pair">
          <Select label="Distance" value={form.radius} disabled={remoteOnly} onChange={(v) => onChange({ radius: +v })}
            options={[5, 10, 25, 50, 100].map((r) => [r, `${r} miles`])} />
          <Select label="Remote jobs" value={form.remote} onChange={(v) => onChange({ remote: v as Form["remote"] })}
            options={[["yes", "Included"], ["no", "Left out"], ["only", "Remote only"]]} />
        </div>

        <Choices legend="Experience level" columns error={errors.levels}>
          {LEVELS.map(([id, name]) => (
            <Choice key={id} checked={form.levels.includes(id)} onChange={() => onChange({ levels: toggle(form.levels, id) })}>{name}</Choice>
          ))}
          <Choice checked={form.include_unclear} onChange={() => onChange({ include_unclear: !form.include_unclear })}>Not stated</Choice>
        </Choices>

        <Choices legend="Job sites" error={errors.sites}
          hint={form.sites.includes("linkedin") ? (each > LINKEDIN_COMFORT
            ? `LinkedIn often blocks after about ${LINKEDIN_COMFORT} searches, and this needs ${each}.` : "LinkedIn is slower and often blocks searches.") : undefined}>
          {SITES.map(([id, name]) => (
            <Choice key={id} checked={form.sites.includes(id)} onChange={() => onChange({ sites: toggle(form.sites, id) })}>{name}</Choice>
          ))}
        </Choices>

        <div className="pair">
          <Select label="Posted" value={form.posted_within_days} onChange={(v) => onChange({ posted_within_days: +v })}
            options={[[1, "Last day"], [3, "Last 3 days"], [7, "Last week"], [14, "Last 2 weeks"], [30, "Last month"]]} />
          <Select label="Job type" value={form.job_type ?? ""} onChange={(v) => onChange({ job_type: (v || null) as Form["job_type"] })}
            options={[["", "Any type"], ["fulltime", "Full-time"], ["parttime", "Part-time"], ["contract", "Contract"], ["temporary", "Temporary"], ["internship", "Internship"]]} />
        </div>

        <div className="field">
          <label htmlFor="pay">Lowest yearly pay</label>
          <div className="money">
            <input id="pay" type="number" inputMode="numeric" min={0} max={1000000} step={1} placeholder="Any" aria-describedby="pay-hint"
              value={form.min_salary ?? ""} onChange={(e) => onChange({ min_salary: e.target.value ? +e.target.value : null })} />
          </div>
          <p className="hint" id="pay-hint">Jobs with no listed pay still show</p>
        </div>

        <Select label="How close the title should be" value={form.closeness} onChange={(v) => onChange({ closeness: v as Form["closeness"] })}
          options={[["close", "This title only"], ["similar", "Similar titles"], ["broad", "Loosely related titles"]]} />

        <TokenInput id="exclude" label="Skip titles containing" values={form.exclude_words} max={20} placeholder="travel" separator={/[,;]/}
          hint="Press Enter after each word" invalid="Type a word to skip." parse={(t) => t.trim().slice(0, 40) || null}
          onChange={(exclude_words) => onChange({ exclude_words })} />
      </div>

      <div className="search-foot">
        {errors.form && <p className="error" role="alert">{errors.form}</p>}
        <div className="search-buttons">
          <button type="submit" className="button primary" disabled={busy} onMouseDown={holdFocus}><SearchIcon />{busy ? "Searching" : "Search jobs"}</button>
          <button type="button" className="button" aria-pressed={saved} onMouseDown={holdFocus} onClick={() => finishThen(onSave)}><SaveIcon />{saved ? "Saved" : "Save"}</button>
        </div>
        <p className="hint">{seconds ? `Usually takes ${durationText(seconds)}` : "Add a job title and a city to start"}</p>
      </div>
    </form>
  );
}

function Select({ label, value, options, disabled, onChange }: { label: string; disabled?: boolean; value: string | number; options: [string | number, string][]; onChange: (v: string) => void }) {
  return (
    <label className="field">
      <span className="label">{label}</span>
      <select value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
        {options.map(([v, name]) => <option key={v} value={v}>{name}</option>)}
      </select>
    </label>
  );
}

function Choices({ legend, error, hint, columns, children }: { legend: string; columns?: boolean; error?: string; hint?: string; children: ReactNode }) {
  return (
    <fieldset className="field">
      <legend>{legend}</legend>
      <div className={columns ? "choices columns" : "choices"}>{children}</div>
      {error ? <p className="error" role="alert">{error}</p> : hint && <p className="hint">{hint}</p>}
    </fieldset>
  );
}

function Choice({ checked, onChange, children }: { checked: boolean; onChange: () => void; children: ReactNode }) {
  return <label className="choice"><input type="checkbox" checked={checked} onChange={onChange} /><span>{children}</span></label>;
}
