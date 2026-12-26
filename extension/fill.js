// Runs in the application page after you click "Fill this page". It fills empty boxes from your saved profile and
// puts a small checkbox beside each field, ticked while the field is full. It never changes a box that already has
// something in it or submits the form. The only checkbox of the form's own that it ticks is "I currently work here".
globalThis.JobHunterFill = (() => {
  const M = globalThis.JobHunterMatch;
  const ID = "data-jobhunter-id";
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
    return { section: education ? "education" : "work", row: Number(/-(\d+)(?:_\d+)?$/.exec(el.id)?.[1] ?? 0) };
  }

  const wordsFor = (o) => o.closest("label") ?? o.labels?.[0];
  const long = (o) => squash(text(wordsFor(o))).length > 24;       // "I agree" or "Yes" says too little on its own
  /** Checkboxes that answer one question, such as a Yes box beside a No box. */
  function together(el, all) {
    const set = el.closest("fieldset,[role=group]");
    const list = all.filter((o) => o.type === "checkbox" && ((el.name && o.name === el.name && o.form === el.form) || (set && o.closest("fieldset,[role=group]") === set)));
    if (list.length > 1 && !list.some((o) => o.required)) return list;       // each required one is a question of its own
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
        while (box && ![...group, ...labels].every((o) => box.contains(o))) box = box.parentElement;
        const set = el.closest("fieldset,[role=radiogroup],[role=group]");
        const label = kind === "checkbox" ? ((group.length === 1 && long(el)) || (group.length === 1 && !/^(i )?(agree|accept|acknowledge|confirm|yes|no)\b/i.test(squash(text(labels[0])))) ? text(labels[0]) : around(el, labels))
          : [set && byIds(set, "aria-labelledby"), text(set?.querySelector("legend"))].find((t) => squash(t)) ?? around(el, labels);
        add({ el, kind, group, label, box, options: group.map((o) => text(o.closest("label") ?? o.labels?.[0]) || o.value) });
      } else if (kind === "button") {
        // Ashby shows Yes and No as a pair of buttons.
        const pair = [...(el.parentElement?.children ?? [])].filter((b) => b.tagName === "BUTTON" && /^(yes|no)$/i.test(b.textContent.trim()));
        if (pair.length !== 2 || !pair.includes(el)) continue;
        [...pair, ...el.parentElement.querySelectorAll("input")].forEach((b) => seen.add(b));
        if (!shown(el)) continue;
        add({ el, kind: "pair", group: pair, label: around(el), box: el.parentElement, options: pair.map((b) => b.textContent) });
      } else if (kind === "file") {
        const own = [el.id, el.name, byIds(el, "aria-labelledby"), ...[...(el.labels ?? [])].map((l) => text(l))].join(" ");
        const near = around(el);
        const resume = !/cover/i.test(own) && (/resume|\bcv\b/i.test(own) || (/resume|\bcv\b/i.test(near.slice(0, 60)) && !/auto-?\s?fill|cover/i.test(near)));
        let box = el;
        while (box.parentElement && !shown(box)) box = box.parentElement;
        // The part of the page that stays put when the site swaps the upload button for a progress bar or the file's name.
        let home = box;
        for (let n = box.parentElement, i = 0; n && n !== document.body && i < 5 && n.querySelectorAll("input:not([type=hidden]),select,textarea").length <= 1; n = n.parentElement, i++) home = n;
        if (resume) add({ el, kind, box, home, label: "Resume *" });
        else if (!/auto-?\s?fill/i.test(near)) add({ el, kind, box, home, label: near, other: true });        // marked, but never filled in
      } else if (!["submit", "reset", "image", "hidden", "password", "search", "range", "color"].includes(kind) && (shown(el) || (el.getAttribute("role") === "combobox" && shown(el.closest("[class*=control]") ?? el)))) {
        const menu = el.tagName === "INPUT" && (el.getAttribute("role") === "combobox" || el.getAttribute("aria-autocomplete") === "list" || el.matches(".location-input"));
        const wrap = menu && el.closest("[class*=control]");
        add({ el, kind: menu ? "menu" : kind, box: wrap || el, label: labelOf(el) });
      }
    }
    return found;
  }

  // ---------- is a field full? ----------

  const PLACEHOLDER = /^(select|choose|pick|please|no answer|none selected|click here)\b|^\W*$/i;
  const FILE_NAME = /[\w)]\.(pdf|docx?|rtf|txt|odt|pages)\b/i;
  /** Whether a field has an answer right now, whoever put it there. */
  function full({ el, kind, group, home }) {
    if (kind === "radio" || kind === "checkbox") return group.some((o) => o.checked);
    if (kind === "pair") return group.some((b) => b.getAttribute("aria-pressed") === "true" || /(^|[_-])(active|selected)/i.test(b.className));
    // Some sites swap the upload box for the file's name.
    if (kind === "file") return (el.isConnected && el.files.length > 0) || FILE_NAME.test(text(home));
    if (kind === "select") { const o = el.selectedOptions[0]; return !!o && !!el.value && !o.disabled && !PLACEHOLDER.test(squash(o.text)); }
    if (kind === "menu" && el.closest("[class*=control]")) return !!chosen(el);
    return !!el.value.trim();
  }

  // ---------- a small checkbox beside each field: ticked when the field is full, empty when it isn't ----------

  const HOST = "jobhunter-marks", SIZE = 16, GAP = 6;
  function newMark() {
    const i = document.createElement("i");
    i.style.cssText = `position:absolute;box-sizing:border-box;width:${SIZE}px;height:${SIZE}px;border:1.5px solid;border-radius:4px`;
    const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg"), tick = document.createElementNS(NS, "path");
    svg.setAttribute("viewBox", "0 0 13 13");
    tick.setAttribute("d", "M2.5 6.8 5.3 9.5 10.5 3.8");
    for (const [k, v] of Object.entries({ fill: "none", stroke: "#fff", "stroke-width": "2", "stroke-linecap": "round", "stroke-linejoin": "round" })) tick.setAttribute(k, v);
    svg.style.cssText = "display:block;width:13px;height:13px";
    svg.append(tick);
    i.append(svg);
    return i;
  }
  function tickMark(i, on) {
    i.dataset.full = on;
    i.style.borderColor = on ? "#15803d" : "#64748b";
    i.style.background = on ? "#15803d" : "#fff";
    i.firstChild.style.visibility = on ? "visible" : "hidden";
  }

  /** Draws the marks in a layer of their own, so the form itself isn't changed, and keeps them up to date. */
  function track() {
    document.getElementById(HOST)?.remove();         // any earlier tracker stops when its layer is gone
    const host = Object.assign(document.createElement("div"), { id: HOST });
    host.setAttribute("aria-hidden", "true");
    host.style.cssText = "all:initial;position:absolute;top:0;left:0;width:0;height:0;z-index:2147483646;pointer-events:none";
    const layer = host.attachShadow({ mode: "closed" });
    document.documentElement.append(host);

    const marks = new Map();        // field -> { q, i }
    let stale = true, scanned = 0;
    const changes = new MutationObserver(() => { stale = true; });
    changes.observe(document.body, { childList: true, subtree: true });

    function scan() {
      stale = false;
      scanned = Date.now();
      const now = new Map(questions().map((q) => [q.el, q]));
      for (const [el, m] of marks) {
        if (now.has(el)) continue;
        // An upload in progress or done: keep its mark until the upload button is back.
        const { kind, home } = m.q;
        if (kind === "file" && home.isConnected && ![...now.values()].some((q) => q.kind === "file" && home.contains(q.el))) { m.q.box = home; continue; }
        m.i.remove();
        marks.delete(el);
      }
      for (const [el, q] of now) {
        const m = marks.get(el);
        if (m) m.q = q;
        else { const i = newMark(); layer.append(i); marks.set(el, { q, i }); }
      }
    }

    function draw() {
      const from = host.getBoundingClientRect(), wide = document.documentElement.clientWidth;
      const all = [...marks.values()].map((m) => ({ ...m, r: (m.q.box ?? m.q.el).getBoundingClientRect() }));
      for (const { q, i, r } of all) {
        const box = q.box ?? q.el, x = r.left + r.width / 2, y = r.top + r.height / 2;
        let show = r.width > 4 && r.height > 4;
        if (show && x >= 0 && x < wide && y >= 0 && y < innerHeight) {        // covered by a menu bar or pop-up, or scrolled out of its panel
          const top = document.elementFromPoint(x, y);
          show = !top || top.contains(box) || !!box.parentElement?.contains(top);
        }
        i.style.display = show ? "" : "none";
        if (!show) continue;
        let left = r.right + GAP, up = r.height > 64 ? r.top + 8 : y - SIZE / 2;
        const taken = all.some((o) => o.i !== i && o.r.width > 4 && o.r.left < left + SIZE && o.r.right > left && o.r.top < up + SIZE && o.r.bottom > up);
        if (taken || left + SIZE > wide) { left = Math.min(r.right - SIZE / 2, wide - SIZE - 1); up = r.top - SIZE / 2; }      // no room beside it, so use the corner
        i.style.left = `${left - from.left}px`;
        i.style.top = `${up - from.top}px`;
        tickMark(i, full(q));
      }
    }

    // Checked on a timer as well as on events, because drop-downs built from scratch don't announce changes.
    function update() {
      if (!host.isConnected) return stop();
      if (document.hidden) return;
      if (stale && Date.now() - scanned > 600) scan();
      draw();
    }
    const soon = () => requestAnimationFrame(update);
    const EVENTS = ["input", "change", "click", "scroll"];
    const timer = setInterval(update, 300);
    function stop() {
      clearInterval(timer);
      changes.disconnect();
      EVENTS.forEach((t) => removeEventListener(t, soon, true));
      removeEventListener("resize", soon);
      host.remove();
    }
    EVENTS.forEach((t) => addEventListener(t, soon, { capture: true, passive: true }));
    addEventListener("resize", soon);
    scan();
    draw();
  }

  // ---------- remembering what you answered ----------

  // Some forms add an error message or the chosen answer to a question's text, so the first wording seen is the one kept.
  const FIRST = (globalThis.JobHunterLabels ??= new WeakMap());
  const asked = () => questions().map((q) => {
    if (!FIRST.has(q.el)) FIRST.set(q.el, q.label);
    return { ...q, label: FIRST.get(q.el) };
  });

  /** The answer now in a field, in words. Empty for files, checkboxes and lists that take several answers. */
  function given(q) {
    const { el, kind, group, options } = q;
    if (kind === "file" || kind === "checkbox" || !full(q)) return "";
    if (kind === "radio") return squash(options[group.findIndex((o) => o.checked)]);
    if (kind === "pair") { const on = group.filter((b) => full({ kind, group: [b] })); return on.length === 1 ? squash(on[0].textContent) : ""; }
    if (kind === "select") return el.multiple ? "" : squash(el.selectedOptions[0].text);
    if (kind === "menu" && el.closest("[class*=control]")) return chosen(el).matches("[class*=multi-value]") ? "" : squash(text(chosen(el)));
    return el.value.trim();
  }

  /** Answers on the page that aren't in the profile yet, for the person to look over. Nothing is saved here. */
  function collect(profile) {
    const headings = selfIdHeadings(), found = new Map();
    for (const q of asked()) {
      const answer = given(q), label = squash(q.label);
      if (!answer || selfId(q.el, headings)) continue;
      const list = ["radio", "pair", "select", "menu"].includes(q.kind);
      const item = M.learn(label, answer, profile, { place: place(q.el), list, preset: q.kind === "select" && q.el.selectedIndex === 0 });
      if (!item) continue;
      const key = M.plain(label), other = found.get(key);
      // The same words asked twice with different answers, such as in two rows, don't say which one to keep.
      found.set(key, other === undefined || other?.answer === item.answer ? item : null);
    }
    return [...found.values()].filter(Boolean);
  }

  /** Fill what we can. Returns one line per question that was filled or still needs the person. */
  async function fill(profile, resume) {
    const out = [], back = document.activeElement, y = scrollY, headings = selfIdHeadings();
    const stop = Date.now() + 12000;       // lists that never load mustn't hold up the rest of the form
    let n = document.querySelectorAll(`[${ID}]`).length;
    const note = (q, state, why = "") => {
      if (!q.el.hasAttribute(ID)) q.el.setAttribute(ID, `${++n}`);
      out.push({ id: q.el.getAttribute(ID), label: squash(q.label).slice(0, 140) || "A box with no label", state, why });
    };
    track();
    const now = new Set();          // jobs whose "I currently work here" is ticked
    const still = (q) => q.kind === "checkbox" && q.group.length === 1 && M.stillThere(squash(q.label), profile, place(q.el));
    const order = (q) => (still(q) ? 0 : q.kind === "file" ? 2 : 1);        // ticking that can remove the end date, and the resume goes last
    for (const q of asked().sort((a, b) => order(a) - order(b))) {
      if (q.kind !== "file" && (!q.el.isConnected || q.el.disabled)) continue;
      if (still(q)) {
        const had = q.el.checked, { row } = place(q.el);
        if (!had) q.el.click();
        await wait(60);
        if (q.el.checked || !q.el.isConnected) now.add(row);
        if (!had) note(q, q.el.checked ? "filled" : "check", q.el.checked ? "" : "You still work here");
        continue;
      }
      if (q.other || (full(q) && !(q.kind === "select" && q.el.selectedIndex === 0)) || (q.kind === "menu" && q.el.value)) continue;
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
        if (a.now) { if (!now.has(place(q.el).row)) note(q, "check", "You still work here, so there's no end date"); continue; }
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
        if (!ok && a.or && q.kind === "select") ok = choose(q.el, { value: a.or });
        if (!ok && a.or && q.kind === "menu") ok = await chooseFromMenu(q.el, { value: a.or }, stop);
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
    let seen = el;
    while (!shown(seen) && seen.parentElement) seen = seen.parentElement;
    seen.scrollIntoView({ block: "center" });
    el.focus({ preventScroll: true });
  }

  return { collect, fill, show };
})();
