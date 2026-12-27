const api = globalThis.browser ?? chrome;
const { blocked, isFormSite } = globalThis.JobHunterPolicy;
const { withLearned } = globalThis.JobHunterMatch;
const APP = ["http://127.0.0.1/*"];
const main = document.getElementById("main");
const BROKEN = "Something went wrong. Close this and try again.";

// ---------- small helpers ----------

/** h("p", { class: "muted" }, "text"). Text is always added as text, never as HTML. */
function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k.startsWith("on") ? el.addEventListener(k.slice(2), v) : v === true ? el.setAttribute(k, "") : v !== false && v != null && el.setAttribute(k, v);
  el.append(...kids.filter((k) => k != null && k !== false));
  return el;
}
const run = async (target, func, args = []) => (await api.scripting.executeScript({ target, func, args, injectImmediately: true })).map((r) => ({ frame: r.frameId, value: r.result }));

const within = (ms, work) => Promise.race([work, new Promise((_, no) => setTimeout(() => no(new Error("Took too long")), ms))]);

async function pageTab() {
  const id = Number(new URLSearchParams(location.search).get("tab"));     // lets the popup be tested in a tab of its own
  return id ? api.tabs.get(id) : (await api.tabs.query({ active: true, currentWindow: true }))[0];
}

// ---------- JobHunter itself, when it's open ----------

const ME = { "X-JobHunter-Extension": "1" };       // tells JobHunter this is the extension, which websites can't claim to be

/** Ask JobHunter for something. */
async function ask(app, path, options = {}) {
  const res = await fetch(`${app}/api/${path}`, { ...options, headers: { ...ME, ...options.headers }, signal: AbortSignal.timeout(8000) });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error ?? "Restart JobHunter to update it.");
  return res;
}

/** Its version if JobHunter is at this address, or null. */
async function versionAt(app) {
  try {
    const about = await (await fetch(`${app}/api/about`, { headers: ME, signal: AbortSignal.timeout(3000) })).json();
    return "can_quit" in about ? about.version : null;
  } catch { return null; }
}

/** Where JobHunter is running, or null. It uses the first free port from 8765. */
async function findApp() {
  const { last } = await api.storage.local.get("last");      // looking everywhere takes a few seconds on Windows
  if (last && await versionAt(last) !== null) return last;
  const all = Array.from({ length: 20 }, (_, i) => `http://127.0.0.1:${8765 + i}`);
  const versions = await Promise.all(all.map(versionAt));
  // A copy run from the source code has no version. If both are open, the downloaded one wins.
  const app = all.find((_, i) => versions[i]) ?? all.find((_, i) => versions[i] !== null) ?? null;
  if (app) await api.storage.local.set({ last: app });
  return app;
}

const base64 = (blob) => new Promise((yes, no) => {
  const r = new FileReader();
  r.onload = () => yes(r.result.slice(r.result.indexOf(",") + 1));
  r.onerror = no;
  r.readAsDataURL(blob);
});

/** Copy the profile from JobHunter if it's open, first giving it any answers this extension is holding.
    Returns null if JobHunter isn't open, or where it is, with the reason if it wouldn't take the answers. */
async function copyFromApp() {
  const app = await findApp();
  if (!app) return null;
  try {
    const { kit, learned = [] } = await api.storage.local.get(["kit", "learned"]);
    let refused = "", kept = false;
    if (learned.length) {
      try {
        await ask(app, "profile/answers", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(learned) });
        kept = true;
      } catch (e) { refused = e.message; }
    }
    const { profile, resumes: listed } = await (await ask(app, "profile")).json();
    const TYPES = { pdf: "application/pdf", docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" };
    const resumes = [];
    for (const r of listed) {
      let data = kit?.resumes.find((o) => o.id === r.id)?.data;
      if (!data) {
        try { data = await base64(await (await ask(app, `resumes/${r.id}`)).blob()); } catch { continue; }
      }
      resumes.push({ id: r.id, name: r.name, is_default: r.is_default, data, type: TYPES[r.name.split(".").pop()] ?? "" });
    }
    await api.storage.local.set({ kit: { profile, resumes, copied: Date.now() }, ...(kept && { learned: [] }) });
    return { app, refused };
  } catch { return null; }
}

/** The name of the job on JobHunter's apply screen, if there is one. */
const jobBeingApplied = (app) => ask(app, "applying").then((r) => r.json()).then((r) => r.name, () => null);

// ---------- the application page ----------

/** Run one of fill.js's jobs in the page, and return each frame's list as one. */
async function onPage(tab, job, ...args) {
  // Only the page itself and known form sites inside it. Ads and other embedded pages never get your details.
  // Something embedded that never finishes loading, such as a captcha, mustn't hold up the form.
  const every = await within(2500, run({ tabId: tab.id, allFrames: true }, () => location.href)).catch(() => [{ frame: 0, value: tab.url }]);
  const frames = every.filter((f) => f.frame === 0 || (isFormSite(f.value) && !blocked(f.value)));
  const { kit, learned = [] } = await api.storage.local.get(["kit", "learned"]);
  const lines = [];
  for (const { frame } of frames) {
    const target = { tabId: tab.id, frameIds: [frame] };
    await api.scripting.executeScript({ target, files: ["match.js", "fill.js"], injectImmediately: true });
    const [r] = await run(target, (job, ...args) => globalThis.JobHunterFill[job](...args), [job, withLearned(kit.profile, learned), ...args]);
    lines.push(...(r?.value ?? []).map((l) => ({ ...l, frame })));
  }
  return lines;
}
const fillPage = (tab, resume) => onPage(tab, "fill", resume ?? null);
const showLine = (tab, l) => run({ tabId: tab.id, frameIds: [l.frame] }, (id) => globalThis.JobHunterFill?.show(id), [l.id]);

// ---------- screens ----------

const ago = (t) => (new Date(t).toDateString() === new Date().toDateString() ? "today" : `on ${new Date(t).toLocaleDateString("en-US", { month: "long", day: "numeric" })}`);

function setUp(problem) {
  const note = h("p", { role: "alert", class: "bad" }, problem ?? "");
  const go = h("button", { class: "main", onclick: async () => {
    // Asked first, while the click still counts: Firefox can leave site access switched off.
    const ok = await api.permissions.request({ origins: APP }).catch(() => true);
    go.disabled = true;
    if (ok && await copyFromApp()) return start().catch(() => setUp(BROKEN));
    go.disabled = false;
    note.textContent = ok ? "JobHunter isn't open. Open it, then try again." : "JobHunter needs that permission to copy your profile.";
  } }, "Copy my profile");
  main.replaceChildren(h("h2", {}, "Copy your profile from JobHunter"),
    h("p", { class: "muted" }, "Open JobHunter first. This extension keeps its own copy on this computer, so it can fill in applications later."), go, note);
}

function results(tab, lines) {
  const group = (state, title, empty) => {
    const mine = lines.filter((l) => l.state === state);
    if (!mine.length) return empty && h("p", { class: "muted" }, empty);
    return h("section", { class: state }, h("h2", {}, title(mine.length)),
      h("ul", {}, ...mine.map((l) => h("li", {}, h("button", { onclick: () => showLine(tab, l) }, h("b", {}, l.label), l.why && h("span", {}, l.why))))));
  };
  const n = (count) => `${count} ${count === 1 ? "box" : "boxes"}`;
  return [
    lines.length ? null : h("p", {}, "There was nothing to fill in here. If the form is on another page, open it and try again."),
    group("check", (c) => `${n(c)} for you to check`),
    group("filled", (c) => `Filled in ${n(c)}`),
    lines.length ? h("p", { class: "muted" }, "Check everything, then submit it yourself.") : null,
  ].filter(Boolean);
}

/** Your answers on this page that aren't saved yet. Nothing is kept until you choose what to save. */
function review(items, done) {
  if (!items.length) return h("p", {}, "There are no new answers on this page to remember. Answer the questions first, then click this again. Checkboxes and personal questions, such as gender or age, are never kept.");
  const rows = items.map((item) => ({ item, box: h("input", { type: "checkbox", checked: item.keep, onchange: () => count() }) }));
  const save = h("button", { class: "main", onclick: async () => {
    const picked = rows.filter((r) => r.box.checked).map(({ item: { question, answer, field } }) => ({ question, answer, field }));
    save.disabled = true;
    try { done(await keep(picked)); } catch { done(BROKEN); }
  } });
  const count = () => {
    const n = rows.filter((r) => r.box.checked).length;
    save.disabled = !n;
    save.textContent = n ? `Save ${n} ${n === 1 ? "answer" : "answers"}` : "Tick the ones to save";
  };
  count();
  return h("section", { class: "keep" }, h("h2", { tabindex: "-1" }, "Save these for next time?"),
    h("p", { class: "muted" }, "They'll be filled in when a form asks the same question."),
    h("ul", {}, ...rows.map(({ item, box }) => h("li", {}, h("label", {}, box, h("span", {}, h("b", {}, item.question), h("span", { class: "said" }, item.answer), item.why && h("em", {}, item.why)))))),
    save, h("button", { onclick: () => done("") }, "Don't save any"));
}

/** Hold on to the answers here, then pass them to JobHunter now if it's open, or the next time it is. */
async function keep(picked) {
  const { learned = [] } = await api.storage.local.get("learned");
  const same = (a, b) => a.question === b.question && a.field === b.field;
  await api.storage.local.set({ learned: [...learned.filter((l) => !picked.some((p) => same(l, p))), ...picked] });
  const app = await copyFromApp();
  if (app && !app.refused) return "Saved to your JobHunter profile.";
  return app ? `Saved in this extension, but JobHunter couldn't take them: ${app.refused}` : "Saved in this extension. JobHunter will add them to your profile the next time both are open.";
}

async function start(copying = copyFromApp()) {
  const tab = await pageTab();
  if (!(await api.storage.local.get("kit")).kit) return setUp();     // the first copy is made only when asked for
  // After that, pick up any changes. If JobHunter doesn't answer at once, carry on with the last copy.
  const open = await within(600, copying).catch(() => undefined);
  let used = false;
  if (open === undefined) void copying.then((late) => late && !used && start(Promise.resolve(late)));
  const { kit, resumeId } = await api.storage.local.get(["kit", "resumeId"]);
  const p = kit.profile, reason = blocked(tab?.url ?? "");
  const known = isFormSite(tab?.url ?? "");

  const pick = h("select", { onchange: () => api.storage.local.set({ resumeId: pick.value }) },
    ...kit.resumes.map((r) => h("option", { value: r.id }, r.name)), h("option", { value: "none" }, "Don't attach a resume"));
  pick.value = [resumeId, kit.resumes.find((r) => r.is_default)?.id].find((id) => id === "none" || kit.resumes.some((r) => r.id === id)) ?? "none";

  const answer = h("div", { role: "status", style: "display:grid;gap:.875rem" });
  const go = h("button", { class: "main", onclick: async () => {
    used = go.disabled = true; go.textContent = "Filling in";
    try { answer.replaceChildren(...results(tab, await fillPage(tab, kit.resumes.find((r) => r.id === pick.value)))); }
    catch { answer.replaceChildren(h("p", { class: "bad" }, "This page doesn't let extensions fill it in. Copy your answers from JobHunter instead.")); }
    go.disabled = false; go.textContent = "Fill this page again";
  } }, "Fill this page");

  const kept = h("div", { role: "status", style: "display:grid;gap:.875rem" });
  const learn = h("button", { onclick: async () => {
    used = learn.disabled = true;
    try {
      kept.replaceChildren(review(await onPage(tab, "collect"), (said) => { kept.replaceChildren(said && h("p", {}, said)); learn.hidden = false; learn.focus(); }));
      if (kept.querySelector("h2")) { learn.hidden = true; kept.querySelector("h2").focus(); }
    } catch { kept.replaceChildren(h("p", { class: "bad" }, "This page doesn't let extensions read your answers. Add them on your JobHunter profile instead.")); }
    learn.disabled = false;
  } }, "Remember my answers");

  const job = open && await jobBeingApplied(open.app);
  const applied = job && h("section", {}, h("h2", {}, "Sent your application?"), h("p", {}, job),
    h("button", { onclick: async (e) => {
      const done = await ask(open.app, "applying/applied", { method: "POST" }).then(() => true, () => false);
      e.target.replaceWith(h("p", { role: "status" }, done ? "Marked as applied in JobHunter." : "Open the job in JobHunter to mark it as applied."));
    } }, "Mark as applied"));

  const forget = h("button", { class: "plain", onclick: () => {
    used = true;
    const yes = h("button", { onclick: async () => {
      await copying;      // or a copy still on its way would put them back
      await api.storage.local.clear(); setUp();
    } }, "Remove them");
    forget.replaceWith(h("div", { class: "row" }, yes, h("button", { onclick: () => start() }, "Keep them")));
    yes.focus();
  } }, "Remove my details from this extension");

  main.replaceChildren(...[
    h("p", { class: "muted" }, `${[p.first_name, p.last_name].filter(Boolean).join(" ") || "Your profile has no name yet"}. Copied from JobHunter ${ago(kit.copied)}.`),
    ...(reason ? [h("p", {}, reason)] : [
      h("label", {}, "Resume", pick), go,
      h("p", { class: "muted" }, known ? "Some sites receive your resume as soon as it's attached, before you submit." : "This site hasn't been tested, so check every box. Some sites receive your resume as soon as it's attached."),
      answer, h("p", { class: "muted" }, "Answered something by hand? Save it before you submit."), learn, kept]),
    applied, forget].filter(Boolean));
}

api.storage.local.setAccessLevel?.({ accessLevel: "TRUSTED_CONTEXTS" })?.catch?.(() => {});
start().catch(() => setUp(BROKEN));
