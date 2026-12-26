import { useEffect, useId, useRef, useState } from "react";
import { api } from "./api";
import { MAX_CITIES } from "./logic";

interface Props { cities: string[]; onChange: (cities: string[]) => void }

/** Chosen cities, plus a box that suggests more as you type. */
export function CityInput({ cities, onChange }: Props) {
  const [text, setText] = useState("");
  const [options, setOptions] = useState<string[]>([]);
  const [active, setActive] = useState(0);
  const [note, setNote] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const listId = useId();
  const open = options.length > 0;

  useEffect(() => {
    if (text.trim().length < 2) { setOptions([]); return; }
    let stale = false;
    const t = setTimeout(async () => {
      const found = await api.cities(text).catch(() => []);
      if (stale) return;
      setOptions(found.filter((c) => !cities.includes(c)));
      setActive(0);
    }, 120);
    return () => { stale = true; clearTimeout(t); };
  }, [text, cities]);

  function add(city: string) {
    if (!cities.includes(city)) onChange([...cities, city]);
    setText(""); setOptions([]); setNote("");
    input.current?.focus();
  }

  /** Typed a full "City, ST" that isn't in our list: the job sites may still know it. */
  function addTyped() {
    if (open) return add(options[active]);
    const m = /^\s*([^,]{2,60}?)\s*,\s*([a-z]{2})\s*$/i.exec(text);
    if (m) add(`${m[1]}, ${m[2].toUpperCase()}`);
    else if (text.trim()) setNote("Pick a city from the list, or type it like Chicago, IL.");
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === "ArrowDown" && open) { e.preventDefault(); setActive((active + 1) % options.length); }
    else if (e.key === "ArrowUp" && open) { e.preventDefault(); setActive((active - 1 + options.length) % options.length); }
    else if (e.key === "Enter" && text.trim()) { e.preventDefault(); addTyped(); }
    else if (e.key === "Escape") setOptions([]);
    else if (e.key === "Backspace" && !text && cities.length) onChange(cities.slice(0, -1));
  }

  return (
    <span className="cities">
      {cities.map((c) => (
        <span className="city" key={c}>
          {c}
          <button type="button" aria-label={`Remove ${c}`} onClick={() => onChange(cities.filter((x) => x !== c))}>×</button>
        </span>
      ))}
      {cities.length < MAX_CITIES && (
        <span className="combo">
          <input
            ref={input} id="city" className="blank" type="text" autoComplete="off" value={text}
            placeholder={cities.length ? "add a city" : "city, state"} aria-label="City"
            role="combobox" aria-expanded={open} aria-controls={listId} aria-autocomplete="list"
            aria-activedescendant={open ? `${listId}-${active}` : undefined}
            onChange={(e) => { setText(e.target.value); setNote(""); }}
            onKeyDown={onKeyDown} onBlur={() => { if (text.trim()) addTypedOnBlur(); setOptions([]); }}
          />
          <ul id={listId} role="listbox" aria-label="Matching cities" hidden={!open}>
            {options.map((c, i) => (
              <li key={c} id={`${listId}-${i}`} role="option" aria-selected={i === active}
                onMouseDown={(e) => { e.preventDefault(); add(c); }} onMouseEnter={() => setActive(i)}>{c}</li>
            ))}
          </ul>
          {note && <span className="field-note" role="alert">{note}</span>}
        </span>
      )}
    </span>
  );

  /** Leaving the box with a complete city typed adds it, so it isn't silently lost. */
  function addTypedOnBlur() {
    const typed = text.trim().toLowerCase();
    const exact = options.find((c) => c.toLowerCase() === typed);
    const m = /^([^,]{2,60}?)\s*,\s*([a-z]{2})$/i.exec(text.trim());
    const city = exact ?? (m && `${m[1]}, ${m[2].toUpperCase()}`);
    if (city) { if (!cities.includes(city)) onChange([...cities, city]); setText(""); }
    else setNote("Pick a city from the list, or type it like Chicago, IL.");
  }
}
