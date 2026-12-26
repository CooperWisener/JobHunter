import { useEffect, useId, useRef, useState, type ClipboardEvent, type KeyboardEvent, type ReactNode } from "react";
import { CloseIcon } from "./icons";

interface Props {
  id: string;
  label: string;
  hint: ReactNode;
  values: string[];
  onChange: (values: string[]) => void;
  max: number;
  placeholder: string;
  error?: string;
  /** Turns typed text into a value, or null if it isn't one. */
  parse: (text: string, suggestions: string[]) => string | null;
  /** Shown when parse returns null. */
  invalid: string;
  suggest?: (text: string) => string[] | Promise<string[]>;
  /** Highlight the first suggestion, so Enter picks it. */
  pickFirst?: boolean;
  disabled?: boolean;
  /** Where to split pasted or typed text into several values. */
  separator: RegExp;
}

/** A box that holds several values, each shown as a removable tag. */
export function TokenInput({ id, label, hint, values, onChange, max, placeholder, error, parse, invalid, suggest, pickFirst, disabled, separator }: Props) {
  const [text, setText] = useState("");
  const [options, setOptions] = useState<string[]>([]);
  const [active, setActive] = useState(-1);
  const [note, setNote] = useState("");
  const input = useRef<HTMLInputElement>(null);
  const listId = useId();
  const list = useRef<HTMLUListElement>(null);
  const open = options.length > 0;
  const message = disabled ? "" : note || error;

  useEffect(() => {
    if (!suggest || text.trim().length < 2) { setOptions([]); return; }
    let stale = false;
    const t = setTimeout(async () => {
      const found = await Promise.resolve(suggest(text)).catch(() => []);
      if (stale) return;
      setOptions(found.filter((o) => !has(values, o)));
      setActive(pickFirst ? 0 : -1);
    }, 100);
    return () => { stale = true; clearTimeout(t); };
    // `suggest` is a new function each render, so only the text and values decide when to look again.
  }, [text, values]);

  // The form scrolls, so make sure the whole list is in view.
  useEffect(() => { if (open) list.current?.scrollIntoView({ block: "nearest" }); }, [open, options]);

  // The form checks this before searching, so half-typed text is never silently dropped.
  useEffect(() => { input.current?.setCustomValidity(note); }, [note, values.length]);

  function add(...items: string[]) {
    const next = [...values];
    for (const item of items) if (!has(next, item) && next.length < max) next.push(item);
    if (next.length > values.length) onChange(next);
    setText(""); setOptions([]); setNote("");
  }

  function commit(typed: string) {
    if (!typed.trim()) return;
    const value = parse(typed, options);
    if (value) return add(value);
    setNote(invalid);
    input.current?.setCustomValidity(invalid); // straight away, for a Search click in the same moment
  }

  function onType(typed: string) {
    setNote("");
    const parts = typed.split(separator);
    if (parts.length === 1) return setText(typed);
    const good = parts.map((p) => parse(p, [])).filter((v) => v !== null);
    if (good.length) add(...good); else setText(typed.replace(separator, ""));
  }

  function onPaste(e: ClipboardEvent<HTMLInputElement>) {
    const lines = e.clipboardData.getData("text").split(/[\n;]+/).map((l) => l.trim()).filter(Boolean);
    const good = lines.map((l) => parse(l, [])).filter((v) => v !== null);
    if (lines.length > 1 && good.length) { e.preventDefault(); add(...good); }
  }

  function onKeyDown(e: KeyboardEvent) {
    if (e.nativeEvent.isComposing) return;
    if (e.key === "ArrowDown" && open) { e.preventDefault(); setActive((active + 1) % options.length); }
    else if (e.key === "ArrowUp" && open) { e.preventDefault(); setActive((active <= 0 ? options.length : active) - 1); }
    else if (e.key === "Enter" && text.trim()) { e.preventDefault(); if (open && active >= 0) add(options[active]); else commit(text); }
    else if (e.key === "Escape" && open) { e.preventDefault(); setOptions([]); }
    else if (e.key === "Backspace" && !text && values.length) onChange(values.slice(0, -1));
  }

  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <div className="combo">
      <div className={message ? "tokens bad" : "tokens"} onMouseDown={(e) => { if (e.target === e.currentTarget) { e.preventDefault(); input.current?.focus(); } }}>
        {values.map((v) => (
          <span className="token" key={v}>
            <span>{v}</span>
            <button type="button" disabled={disabled} aria-label={`Remove ${v}`} onClick={() => { onChange(values.filter((x) => x !== v)); input.current?.focus(); }}><CloseIcon /></button>
          </span>
        ))}
        <input
          ref={input} id={id} type="text" disabled={disabled} autoComplete="off" value={text} readOnly={values.length >= max}
          placeholder={values.length >= max ? "" : values.length ? "Add another" : placeholder}
          role={suggest ? "combobox" : undefined} aria-expanded={suggest ? open : undefined} aria-controls={suggest ? listId : undefined}
          aria-autocomplete={suggest ? "list" : undefined} aria-activedescendant={open && active >= 0 ? `${listId}-${active}` : undefined}
          aria-invalid={!!message} aria-describedby={`${id}-hint`}
          onChange={(e) => onType(e.target.value)} onKeyDown={onKeyDown} onPaste={onPaste}
          onBlur={() => { commit(text); setOptions([]); }}
        />
      </div>
      {suggest && (
        <ul ref={list} className="options" id={listId} role="listbox" aria-label={`${label} suggestions`} hidden={!open}>
          {options.map((o, i) => (
            <li key={o} id={`${listId}-${i}`} role="option" aria-selected={i === active}
              onMouseDown={(e) => { e.preventDefault(); add(o); }} onMouseEnter={() => setActive(i)}>{o}</li>
          ))}
        </ul>
      )}
      </div>
      <p id={`${id}-hint`} className={message ? "error" : "hint"} role={message ? "alert" : undefined}>
        {message || (values.length >= max ? `That's the most you can search at once (${max}).` : hint)}
      </p>
    </div>
  );
}

const has = (list: string[], item: string) => list.some((x) => x.toLowerCase() === item.toLowerCase());
