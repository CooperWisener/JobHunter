// Runs in the application page after you click "Fill this page". It fills empty boxes from your saved profile and
// outlines them. It never changes a box that already has something in it, ticks a checkbox, or submits a form.
globalThis.JobHunterFill = (() => {
  const M = globalThis.JobHunterMatch;
  const ID = "data-jobhunter-id", MARK = "data-jobhunter";
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const squash = (s) => (s ?? "").replace(/[*✱]/g, " ").replace(/\s+/g, " ").trim();

  /** Text of a node, leaving out controls, hidden parts and anything in `skip`. */
  function text(node, skip = [], inside = false) {
    if (!node) return "";
    if (node.nodeType === Node.TEXT_NODE) return node.data;
    if (node.nodeType !== Node.ELEMENT_NODE || skip.includes(node) || node.matches("select,textarea,button,script,style,svg,[role=listbox],[role=log]")
      || (inside && getComputedStyle(node).display === "none")) return "";
    return [...node.childNodes].map((n) => text(n, skip, true)).join(" ");
  }
  const byIds = (el, attr) => (el.getAttribute(attr) ?? "").split(/\s+/).filter(Boolean).map((id) => text(document.getElementById(id))).join(" ");

  function shown(el) {
    if (el.closest("[aria-hidden=true]")) return false;
    const r = el.getBoundingClientRect(), s = getComputedStyle(el);
    return r.width > 4 && r.height > 4 && s.visibility !== "hidden" && s.opacity !== "0" && r.right + scrollX > 0 && r.bottom + scrollY > 0;
  }

  /** The words closest to some controls: how unlabeled boxes and groups of choices get their question. */
  function around(el, skip = []) {
    for (let n = el.parentElement, i = 0; n && n !== document.body && i < 9; n = n.parentElement, i++) {
      const t = text(n, skip);
      if (squash(t).length > 2) return t.slice(0, 600);
    }
    return "";
  }

  const VAGUE = /^(type|start typing|select|search|enter|choose|your (answer|response)|https?:|e\.?g|hello@|name@|[\d(+])/i;
  function labelOf(el) {
    const hint = el.placeholder && !VAGUE.test(el.placeholder.trim()) ? el.placeholder : "";
    return [byIds(el, "aria-labelledby"), [...(el.labels ?? [])].map((l) => text(l)).join(" "), el.getAttribute("aria-label"), hint,
      M.named(el.name) || M.named(el.id)].find((t) => squash(t)) ?? around(el);
  }

  const required = (el, label) => el.required || el.getAttribute("aria-required") === "true" || /[*✱]/.test(label);
  /** Whether a box belongs to the voluntary self-identification part of a form: under its heading, or in a block that mentions it. */
  function selfId(el, headings) {
    if (headings.some((h) => h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING)) return true;
    // Stop before the block that also holds the contact details: that's the whole form.
    for (let n = el.parentElement, i = 0; n && n !== document.body && i < 7 && !n.querySelector("input[type=email],[id*=email i],[name*=email i]"); n = n.parentElement, i++)
      if (M.SELF_ID.test((n.textContent ?? "").slice(0, 6000))) return true;
    return false;
  }
  const selfIdHeadings = () => [...document.querySelectorAll("h1,h2,h3,h4,h5,h6,legend,[role=heading]")].filter((h) => M.SELF_ID.test(h.textContent) && shown(h));
  const say = (el, ...types) => types.forEach((t) => el.dispatchEvent(new Event(t, { bubbles: true })));

  // ---------- each kind of control: returns true if it took the answer ----------

  function type(el, value) {
    el.focus({ preventScroll: true });
    el.value = value;       // the browser's own setter, so React and similar notice the change
    say(el, "input", "change");
    el.blur();
    return M.norm(el.value).replace(/ /g, "") === M.norm(value).replace(/ /g, "");      // some boxes tidy up a phone number
  }

  function choose(el, a) {
    const i = M.pick([...el.options].map((o) => o.text), a.value, a.kind);
    if (i < 0) return false;
    el.selectedIndex = i;
    say(el, "input", "change");
    return true;
  }

  const mouse = (el, ...types) => types.forEach((t) => el.dispatchEvent(new MouseEvent(t, { bubbles: true, cancelable: true, button: 0 })));

  const LEVER = ".dropdown-location";       // Lever's city list isn't marked up as a list
  /** The options now showing for a drop-down built from scratch. */
  function optionsOf(el) {
    const list = document.getElementById(el.getAttribute("aria-controls") || el.getAttribute("aria-owns"));
    if (list) return [...list.querySelectorAll("[role=option]")];
    const near = [...(el.parentElement?.querySelectorAll(LEVER) ?? [])];
    if (near.length) return near.filter(shown);
    const open = [...document.querySelectorAll("[role=listbox]")].filter(shown);
    return open.length === 1 ? [...open[0].querySelectorAll("[role=option]")] : [];
  }
  const chosen = (el) => { const wrap = el.closest("[class*=control]"); return wrap?.querySelector("[class*=single-value],[class*=singleValue],[class*=multi-value]") ?? null; };
  /** Type into a searchable list. Some sites search on the change itself, others (Lever) on the key press. */
  function put(el, value) {
    const key = value.slice(-1) || "Backspace";
    el.dispatchEvent(new KeyboardEvent("keydown", { key, bubbles: true }));
    el.value = value;
    el.dispatchEvent(new InputEvent("input", { bubbles: true, data: value, inputType: "insertText" }));
    el.dispatchEvent(new KeyboardEvent("keyup", { key, bubbles: true }));
  }

  /** Drop-downs built from scratch, as on Greenhouse: open it, search if needed, and click the matching option.
      If nothing matches, the box is left empty. */
  async function chooseFromMenu(el, a, stop) {
    const find = () => { const all = optionsOf(el), i = M.pick(all.map((o) => o.textContent), a.value, a.kind); return i < 0 ? null : all[i]; };
    /** Waits for the list to settle, so a match in a half-loaded list isn't taken for the only one. */
    const settle = async (ms) => {
      let last = "", same = 0;
      for (const end = Date.now() + ms; Date.now() < end;) {
        await wait(80);
        const now = optionsOf(el).map((o) => o.textContent).join("|");
        same = now && now === last ? same + 1 : 0;
        last = now;
        if (same >= 3 && find()) return find();
      }
      return find();
    };
    el.focus({ preventScroll: true });
    mouse(el.closest("[class*=control]") ?? el, "mousedown", "mouseup", "click");
    let hit = await settle(700);
    if (!hit && el.tagName === "INPUT" && !el.readOnly) for (const term of M.searches(a.value, a.kind)) {
      if (Date.now() > stop) break;
      put(el, term);
      await wait(550);         // sites wait for a pause in typing before they search
      if ((hit = await settle(2200))) break;
    }
    if (hit) { mouse(hit, "mousedown", "mouseup", "click"); await wait(120); }
    const ok = !!hit && (el.closest("[class*=control]") ? !!chosen(el) : !!el.value);
    if (!ok) { if (el.value) put(el, ""); el.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true })); }
    el.blur();
    return ok;
  }

  function attach(el, resume) {
    const ending = "." + resume.name.split(".").pop().toLowerCase();
    if (el.accept && !el.accept.toLowerCase().includes(ending) && !el.accept.includes(resume.type) && !el.accept.includes("*")) return false;
    const bytes = Uint8Array.from(atob(resume.data), (c) => c.charCodeAt(0));
    const files = new DataTransfer();
    files.items.add(new File([bytes], resume.name, { type: resume.type }));
    el.files = files.files;
    if (el.files.length !== 1) return false;
    say(el, "input", "change");
    return true;
  }

  // ---------- finding the questions on the page ----------

  /** { section, row } for a box inside the form's list of schools or jobs. */
  function place(el) {
    const box = el.closest("[class*=education i],[id*=education i],[class*=employment i],[id*=employment i]");
    if (!box || box.matches("html,body") || box.querySelector("input[type=email]") || box.querySelectorAll("input,select,textarea").length > 40) return {};
    const education = /education/i.test(`${box.id} ${box.getAttribute("class")}`);
    return { section: education ? "education" : "work", row: Number(/-(\d+)$/.exec(el.id)?.[1] ?? 0) };
  }

  const wordsFor = (o) => o.closest("label") ?? o.labels?.[0];
  const long = (o) => squash(text(wordsFor(o))).length > 24;       // "I agree" or "Yes" says too little on its own
  /** Checkboxes that answer one question, such as a Yes box beside a No box. */
  function together(el, all) {
    if (long(el)) return [el];
    const boxes = all.filter((o) => o.type === "checkbox"), words = boxes.map(wordsFor).filter(Boolean);
    let n = el.parentElement;
    while (n && n !== document.body && squash(text(n, words)).length <= 2) n = n.parentElement;
    const mine = n && n !== document.body ? boxes.filter((o) => n.contains(o) && !long(o)) : [];
    return mine.length ? mine : [el];
  }

  function questions() {
    const found = [], seen = new Set();
    const all = [...document.querySelectorAll("input,select,textarea,button")];
    const add = (q) => found.push({ label: "", ...q });
    for (const el of all) {
      if (seen.has(el) || el.disabled || el.readOnly) continue;
      const kind = el.tagName === "INPUT" ? el.type : el.tagName.toLowerCase();
      if (kind === "radio" || kind === "checkbox") {
        const group = kind === "checkbox" ? together(el, all) : el.name ? all.filter((o) => o.type === "radio" && o.name === el.name && o.form === el.form) : [el];
        group.forEach((o) => seen.add(o));
        const labels = group.map((o) => o.closest("label") ?? o.labels?.[0]).filter(Boolean);
        if (![...labels, ...group].some(shown)) continue;
        let box = el.parentElement;
        while (box && !group.every((o) => box.contains(o))) box = box.parentElement;
        const set = el.closest("fieldset,[role=radiogroup],[role=group]");
        const label = kind === "checkbox" ? (long(el) || (group.length === 1 && !/^(i )?(agree|accept|acknowledge|confirm|yes|no)\b/i.test(squash(text(labels[0])))) ? text(labels[0]) : around(el, labels))
          : [set && byIds(set, "aria-labelledby"), text(set?.querySelector("legend"))].find((t) => squash(t)) ?? around(el, labels);
        add({ el, kind, group, label, box, options: group.map((o) => text(o.closest("label") ?? o.labels?.[0]) || o.value), done: group.some((o) => o.checked) });
      } else if (kind === "button") {
        // Ashby shows Yes and No as a pair of buttons.
        const pair = [...(el.parentElement?.children ?? [])].filter((b) => b.tagName === "BUTTON" && /^(yes|no)$/i.test(b.textContent.trim()));
        if (pair.length !== 2 || !pair.includes(el)) continue;
        [...pair, ...el.parentElement.querySelectorAll("input")].forEach((b) => seen.add(b));
        if (!shown(el)) continue;
        add({ el, kind: "pair", group: pair, label: around(el), box: el.parentElement, options: pair.map((b) => b.textContent),
          done: pair.some((b) => b.getAttribute("aria-pressed") === "true" || /(^|[_-])(active|selected)/i.test(b.className)) });
      } else if (kind === "file") {
        const own = [el.id, el.name, byIds(el, "aria-labelledby"), ...[...(el.labels ?? [])].map((l) => text(l))].join(" ");
        const near = around(el);
        const resume = !/cover/i.test(own) && (/resume|\bcv\b/i.test(own) || (/resume|\bcv\b/i.test(near.slice(0, 60)) && !/auto-?\s?fill|cover/i.test(near)));
        let box = el;
        while (box.parentElement && !shown(box)) box = box.parentElement;
        if (resume) add({ el, kind, box, label: "Resume *", done: el.files.length > 0 });
      } else if (!["submit", "reset", "image", "hidden", "password", "search", "range", "color"].includes(kind) && (shown(el) || (el.getAttribute("role") === "combobox" && shown(el.closest("[class*=control]") ?? el)))) {
        const menu = el.tagName === "INPUT" && (el.getAttribute("role") === "combobox" || el.getAttribute("aria-autocomplete") === "list" || el.matches(".location-input"));
        const wrap = menu && el.closest("[class*=control]");
        add({ el, kind: menu ? "menu" : kind, box: wrap || el, label: labelOf(el),
          done: kind === "select" ? !!el.value && el.selectedIndex > 0 : !!el.value || !!(wrap && chosen(el)) });
      }
    }
    return found;
  }

  // ---------- outlines ----------

  function style() {
    if (document.getElementById("jobhunter-style")) return;
    const s = Object.assign(document.createElement("style"), { id: "jobhunter-style" });
    const at = (state) => `[${MARK}="${state}"]`.repeat(3);      // repeated to win over the site's own outline rules
    s.textContent = `${at("filled")}{outline:3px solid #15803d!important;outline-offset:2px!important}${at("check")}{outline:3px dashed #ca8a04!important;outline-offset:2px!important}`;
    document.head.append(s);
  }
  function mark(box, state) {
    box.setAttribute(MARK, state);
    if (state !== "check") return;
    const clear = () => { box.removeAttribute(MARK); ["input", "change"].forEach((t) => box.removeEventListener(t, clear)); };
    ["input", "change"].forEach((t) => box.addEventListener(t, clear));
    if (box.querySelector("button")) box.addEventListener("click", clear, { once: true });
  }

  /** Fill what we can. Returns one line per question that was filled or still needs the person. */
  async function fill(profile, resume) {
    style();
    const out = [], back = document.activeElement, y = scrollY, headings = selfIdHeadings();
    const stop = Date.now() + 12000;       // lists that never load mustn't hold up the rest of the form
    let n = document.querySelectorAll(`[${ID}]`).length;
    const note = (q, state, why = "") => {
      mark(q.box ?? q.el, state);
      if (!q.el.hasAttribute(ID)) q.el.setAttribute(ID, `${++n}`);
      out.push({ id: q.el.getAttribute(ID), label: squash(q.label).slice(0, 140) || "A box with no label", state, why });
    };
    for (const q of questions().sort((a, b) => (a.kind === "file") - (b.kind === "file"))) {   // resume last
      if (q.done) continue;
      const must = required(q.el, q.label);
      try {
        if (q.kind === "file") {
          if (resume) note(q, ...(attach(q.el, resume) ? ["filled"] : ["check", "Attach your resume here"]));
          else note(q, "check", "Attach your resume here");
          continue;
        }
        if (q.kind === "checkbox") { if (must) note(q, "check", "Yours to answer"); continue; }
        const a = selfId(q.el, headings) ? { personal: true } : M.answer(squash(q.label), profile, place(q.el));
        if (a.personal) { if (must) note(q, "check", "Yours to answer"); continue; }
        if (!a.value) { note(q, "check", a.check ?? "No saved answer"); continue; }
        if (q.kind === "menu" && a.kind === "city" && profile.state) Object.assign(a, { kind: "location", value: `${profile.city}, ${profile.state}` });
        let ok;
        if (q.kind === "radio" || q.kind === "pair") {
          const i = M.pick(q.options, a.value, a.kind);
          if (i >= 0) q.group[i].click();
          ok = i >= 0;
        } else if (q.kind === "select") ok = choose(q.el, a);
        else if (q.kind === "menu") ok = await chooseFromMenu(q.el, a, stop);
        else {
          const v = M.shape(a.value, q.kind, q.el.maxLength);
          ok = v !== null && type(q.el, v);
        }
        if (!ok) note(q, "check", ["menu", "select"].includes(q.kind) ? `Couldn't find "${a.value.slice(0, 60)}" in this list` : `Your saved answer is "${a.value.slice(0, 60)}"`);
        else note(q, a.check && q.kind !== "menu" ? "check" : "filled", q.kind === "menu" ? "" : a.check);
      } catch (e) {
        note(q, "check", "This box couldn't be filled in");
      }
    }
    if (back instanceof HTMLElement) back.focus({ preventScroll: true });
    scrollTo(scrollX, y);
    return out;
  }

  function show(id) {
    const el = document.querySelector(`[${ID}="${CSS.escape(id)}"]`);
    if (!el) return;
    (shown(el) ? el : el.closest(`[${MARK}]`) ?? el.parentElement).scrollIntoView({ block: "center" });
    el.focus({ preventScroll: true });
  }

  return { fill, show };
})();
