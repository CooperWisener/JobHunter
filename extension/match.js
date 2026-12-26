// Decides which saved answer, if any, belongs in a box. It works on text only, so it can be tested without a browser.
// The rule throughout: leave a box empty rather than risk a wrong or untrue answer.
globalThis.JobHunterMatch = (() => {
  const norm = (s) => (s ?? "").toLowerCase().replace(/\((optional|required)\)/g, " ").replace(/['’.]/g, "").replace(/[^a-z0-9%$+]+/g, " ").replace(/\b(optional|required)$/, "").trim();

  // Only the person can answer or agree to these.
  const PERSONAL = /\b(gender|sex|race|racial|ethnic\w*|hispanic|latino|veteran|disab\w*|lgbt\w*|sexual|pronouns?|birth\w*|dob|age|social security|ssn|passport|password|signature|sign|certify|certif\w*|agree\w*|consent|acknowledge|confirm that|criminal|convict\w*|felony|clearance|18 years|captcha)\b/;
  const SELF_ID = /voluntary self[ -]identification|form cc-?305/i;

  const ASK = "(?:what (?:is|are) |whats |please (?:provide|enter|select|choose|confirm|share) )?(?:the |your )*";
  const LIVE = "(?:reside|live|located|based|living|residing)";
  const box = (...res) => new RegExp(res.map((r) => `^${ASK}(?:${r})$`).join("|"));
  const BOXES = [
    ["first_name", box("(?:legal )?(?:first|given) name(?: legal)?")],
    ["last_name", box("(?:legal )?(?:last|family) name(?: legal)?", "surname")],
    ["preferred_name", box("preferred (?:first )?name(?: if different.*)?", "name youd prefer .*")],
    ["full_name", box("(?:full |legal |full legal )?name")],
    ["email", box("(?:confirm )?(?:your )?e ?mail(?: address)?")],
    ["phone", box("(?:mobile |cell |primary )?(?:tele)?phone(?: number)?")],
    ["street", box("(?:street |home |mailing |current )?address(?: line 1)?")],
    ["city", box("(?:current |home address )?city", `(?:what|which|in which|in what) city (?:do|are) you (?:currently )?${LIVE}(?: in)?`)],
    ["state", box("(?:current |us |home address )?(?:state|state province|state region|state or province)(?: of residence)?",
      `(?:in )?(?:which|what) (?:us )?state(?: or (?:canadian )?province)? (?:do|are) you (?:currently |permanently )?${LIVE}(?: in)?`, `state in which you (?:currently )?${LIVE}`)],
    ["zip", box("(?:home address )?(?:zip|postal)(?: ?code)?(?: postal code)?(?: of your (?:primary )?residence)?", "postcode", "zip code postal code non us.*")],
    ["country", box("(?:current |home address )?country(?: of residence)?(?: from the list.*)?", "current country of residence",
      `(?:in )?(?:which|what) country (?:do|are) you (?:currently )?${LIVE}(?: in)?`, `country in which you (?:are )?(?:currently )?${LIVE}`)],
    ["location", box("(?:current )?location(?: city)?", "city state(?: country)?", `where (?:are|do) you (?:currently )?${LIVE}`)],
    ["linkedin", box("linked ?in(?: profile)?(?: url| link)?")],
    ["linkedin_or_website", box("linkedin or (?:personal )?website", "professional profile linkedin.*")],
    ["github", box("github(?: profile| handle)?(?: url| link)?(?: if applicable)?")],
    ["website", box("(?:personal |other )?(?:website|portfolio|website or portfolio|portfolio or website|personal site)(?: url| link)?")],
    ["website_or_github", box("website or github", "website link github.*")],
    ["pay", box("(?:desired |expected |target |base )*(?:salary|pay|compensation)(?: expectations?| requirements?| range)?(?: for (?:this|a new) (?:position|role|job))?")],
    ["start_date", box("(?:earliest |desired |available |preferred |possible )*start date", "date available", "(?:when|how soon) (?:can|could|are|would) you (?:be )?(?:able |available )?(?:to )?start")],
    ["employer", box("current (?:company|employer)")],
    ["recent_employer", box("(?:name of your )?(?:current or )?most recent (?:company|employer)")],
    ["job_title", box("current (?:job )?title")],
    ["school", box("(?:school|college|university|college or university|school or university)(?: name)?")],
    ["degree", box("degree(?: type)?")],
    ["subject", box("discipline", "major", "(?:field|area) of study", "degree major")],
    ["graduation", box("(?:expected |anticipated )*graduation (?:date|year)")],
    ["highest", box("highest (?:level of )?(?:education|degree)(?: level)?(?: (?:you have )?(?:completed|obtained|attained|earned|received))?")],
    ["skills", box("(?:key )?skills")],
    ["heard_about", /^(how|where) (did|have) you (first )?(hear|heard|learn|learned|find|found)( out)? about\b/],
    ["cover_letter", /^cover letter( text)?$/],
  ];
  // Inside a row of schools or jobs, short labels such as "Title" or "Start date year" have a clear meaning.
  const ROW = {
    education: [["school", /^(school|college|university|institution)( name)?$/], ["degree", /^degree( type)?$/], ["subject", /^(discipline|major|field of study|area of study)$/]],
    work: [["employer", /^(company|employer)( name)?$/], ["title", /^((job|position) )?title$|^position$/], ["location", /^location$/], ["description", /^((job|role) )?(description|responsibilities|duties)$/]],
  };
  const DATE = /^(start|from|end|to)( date)?( (month|year))?$/;

  // Used only when a box has no label at all.
  const NAMES = { firstname: "first name", first_name: "first name", lastname: "last name", last_name: "last name", email: "email", phone: "phone",
    address: "address", street: "address", city: "city", state: "state", region: "state", zip: "zip", postcode: "zip", postal: "zip", country: "country" };
  const named = (s) => NAMES[(s ?? "").toLowerCase()] ?? "";

  const EDIT = "Edit this for the job";
  const UNSURE = "Read this one carefully";

  /** Questions with a Yes or No in the profile. `undefined` means the question isn't one of them. */
  function yesNo(raw, q, p) {
    if (/^if\b/.test(q)) return undefined;        // a follow-up to another question
    const sponsor = /\bsponsor/.test(q);
    const mayWork = /\b(authorized|authorised|eligible|entitled|legally able|permitted|right) to (lawfully |legally )?work\b/.test(q);
    if (mayWork || sponsor) {
      if (/\bnot\b|\bunable\b|\bwithout\b|\bany employer\b/.test(q) || (mayWork && sponsor)) return { check: UNSURE };
      if (mayWork) return /United States|\bU\.?S\.?A?\b/.test(raw) ? { value: p.work_authorized } : { check: UNSURE };
      if (!/\b(require|need)/.test(q)) return { check: UNSURE };
      // The saved answer covers "now or later". A "No" fits either half; a "Yes" only fits a question about both.
      if (p.needs_sponsorship === "Yes" && !(/\b(now|current\w*)\b/.test(q) && /\bfuture\b|\blater\b/.test(q))) return { check: UNSURE };
      return { value: p.needs_sponsorship };
    }
    const tail = "( for (this|the) (role|position|job)| if (needed|necessary|required))?$";
    if (new RegExp(`^(are you |would you be )?(willing|able|open) to relocat(e|ing)${tail}`).test(q)) return { value: p.relocate };
    if (new RegExp(`^(are you |would you be )?(willing|able|open) to travel(ing)?${tail}`).test(q)) return { value: p.travel };
    if (/\brelocat|\bwilling to travel\b/.test(q)) return { check: UNSURE };
    if (/^are you (currently|presently) (employed|working)$/.test(q)) return p.work.some(present) ? { value: "Yes" } : {};
    if (new RegExp(`^(are|do) you (currently )?${LIVE} in the (us|usa|united states|united states of america)$`).test(q)) return p.country ? { value: US.includes(norm(p.country)) ? "Yes" : "No" } : {};
    return undefined;
  }

  // A job with no end date isn't assumed to be current: it may just not have been filled in.
  const present = (w) => !!w && (w.current === true || /present|current|now/i.test(w.end ?? ""));

  const MONTHS = "january february march april may june july august september october november december".split(" ");
  /** { month, year } from "09/23", "9/2023", "2023-09", "Sept 2023" or "2023". Null if it isn't clear. */
  function when(text, now = new Date()) {
    const t = (text ?? "").trim().toLowerCase();
    let m, month = 0, year;
    if ((m = /^(\d{1,2})[/.-](?:\d{1,2}[/.-])?(\d{4}|\d{2})$/.exec(t))) [month, year] = [+m[1], m[2]];
    else if ((m = /^(\d{4})(?:[/.-](\d{1,2})(?:[/.-]\d{1,2})?)?$/.exec(t))) [year, month] = [m[1], +(m[2] ?? 0)];
    else if ((m = /^([a-z]{3,9})\.?,? (\d{4})$/.exec(t))) [month, year] = [MONTHS.findIndex((n) => n.startsWith(m[1].slice(0, 3))) + 1 || 99, m[2]];
    else return null;
    if (month > 12) return null;
    if (year.length === 2) year = +year > (now.getFullYear() + 10) % 100 ? `19${year}` : `20${year}`;
    return { month, year: +year };
  }
  const finished = (e, now = new Date()) => { const d = when(e.end, now); return !!d && (d.year < now.getFullYear() || (d.year === now.getFullYear() && d.month > 0 && d.month <= now.getMonth())); };

  function datePart(text, part) {
    const d = when(text);
    if (!d) return {};
    if (part === "year") return { kind: "year", value: `${d.year}` };
    if (!d.month) return part === "month" ? {} : { kind: "date", value: `${d.year}` };
    const month = MONTHS[d.month - 1], name = month[0].toUpperCase() + month.slice(1);
    return part === "month" ? { kind: "month", value: name } : { kind: "date", value: `${name} ${d.year}` };
  }

  /** A box in one row of the schools or jobs on the form. `undefined` means the label isn't one of a row's boxes. */
  function rowAnswer(q, p, { section, row = 0 }) {
    const d = DATE.exec(q), known = ROW[section].find(([, re]) => re.test(q));
    if (!d && !known) return undefined;
    const entry = (section === "work" ? p.work : p.education)[row];
    if (!entry) return {};
    if (d && !/start|from/.test(d[1]) && section === "work" && present(entry)) return { now: true };
    if (d) return datePart(/start|from/.test(d[1]) ? entry.start : entry.end, d[4]);
    const kind = known[0];
    return entry[kind] ? { kind: section === "work" ? `work_${kind}` : kind, value: entry[kind] } : {};
  }

  /** Whether a checkbox beside a job says you still work there, and you do. The only kind of checkbox ever ticked. */
  function stillThere(label, p, { section, row = 0 }) {
    return section === "work" && present(p.work[row]) && /^(i )?(am )?(currently|still|presently) (work|working|employed)( here| there| at this (company|job)| in this (role|position|job))?$|^(this is my )?(current|present) (role|job|position|employer|company)$/.test(norm(label));
  }

  // The same question, whether or not it says "please" or "select all that apply".
  const plain = (s) => norm(s).replace(/\b(please|the|a|an|your)\b|\bselect all that apply\b/g, " ").replace(/ +/g, " ").trim();

  const ownAnswer = (label, p) => p.answers.find((a) => a.answer.trim() && plain(a.question) === plain(label));

  /** { value, check } for a box. `check` says why the person should look at it. `personal` is never filled in.
      `place` is { section, row } for a box inside a list of schools or jobs. */
  function answer(label, p, place = {}) {
    const q = norm(label);
    if (!q) return {};
    if (PERSONAL.test(q)) return { personal: true };
    const own = ownAnswer(label, p);
    const inRow = place.section && rowAnswer(q, p, place);
    // Your schools and jobs come first. An answer of your own is for lists that don't have what your profile says.
    if (inRow) return !own || place.row ? inRow : inRow.value ? { ...inRow, or: own.answer } : inRow.now ? inRow : { value: own.answer };
    if (own) return { value: own.answer };
    const yn = yesNo(label, q, p);
    if (yn) return yn;
    const kind = BOXES.find(([, re]) => re.test(q))?.[0];
    // "Name" or "Phone" beside a past job means the employer's, not yours.
    if (place.section && (place.row || !["school", "degree", "subject", "graduation", "highest", "recent_employer", "employer", "job_title"].includes(kind))) return {};
    const job = p.work.find(present), school = p.education[0];
    if (kind === "graduation") return datePart(school?.end, /year$/.test(q) ? "year" : "");
    // Only degrees already earned count, so someone still studying answers this one themselves.
    if (kind === "highest" && p.education.some((e) => !finished(e))) return { check: UNSURE };
    const special = {
      full_name: p.first_name && p.last_name ? `${p.first_name} ${p.last_name}` : "",
      location: [p.city, p.state].filter(Boolean).join(", "),
      linkedin_or_website: p.linkedin || p.website,
      website_or_github: p.website || p.github,
      employer: job?.employer ?? "", job_title: job?.title ?? "", recent_employer: (job ?? p.work[0])?.employer ?? "",
      school: school?.school ?? "", degree: school?.degree ?? "", subject: school?.subject ?? "",
      highest: p.education.map((e) => e.degree).sort((a, b) => level(b) - level(a))[0] ?? "",
    };
    const value = kind ? special[kind] ?? p[kind] : "";
    if (!value) return {};
    return { kind, value, ...(kind === "cover_letter" ? { check: EDIT } : kind === "location" ? { check: "Make sure your city was accepted" } : {}) };
  }

  const STATES = Object.fromEntries(("AL Alabama,AK Alaska,AZ Arizona,AR Arkansas,CA California,CO Colorado,CT Connecticut,DE Delaware,DC District of Columbia,FL Florida,GA Georgia,HI Hawaii,ID Idaho,IL Illinois,IN Indiana,IA Iowa,KS Kansas,KY Kentucky,LA Louisiana,ME Maine,MD Maryland,MA Massachusetts,MI Michigan,MN Minnesota,MS Mississippi,MO Missouri,MT Montana,NE Nebraska,NV Nevada,NH New Hampshire,NJ New Jersey,NM New Mexico,NY New York,NC North Carolina,ND North Dakota,OH Ohio,OK Oklahoma,OR Oregon,PA Pennsylvania,PR Puerto Rico,RI Rhode Island,SC South Carolina,SD South Dakota,TN Tennessee,TX Texas,UT Utah,VT Vermont,VA Virginia,WA Washington,WV West Virginia,WI Wisconsin,WY Wyoming")
    .split(",").map((s) => [s.slice(0, 2).toLowerCase(), s.slice(3).toLowerCase()]));
  const US = ["united states", "united states of america", "usa", "us"];

  // ---------- schools and degrees, which every site words differently ----------

  const words = (s) => norm(s.replace(/\([^)]*\)/g, " ")).split(" ").filter((w) => w && !["of", "the", "at", "and", "in"].includes(w));
  /** Whether two names are the same school: "UW-Madison" and "University of Wisconsin - Madison". Letters alone, such as "MIT", aren't enough. */
  function sameSchool(a, b) {
    const fits = (x, y, literal) => {
      if (!x.length || !y.length) return !x.length && !y.length && literal;
      if (x[0] === y[0] && fits(x.slice(1), y.slice(1), true)) return true;
      const n = x[0].length;
      return n >= 2 && n <= 5 && y.length >= n && y.slice(0, n).map((w) => w[0]).join("") === x[0] && fits(x.slice(1), y.slice(n), literal);
    };
    const [x, y] = [words(a), words(b)];
    return fits(x, y, false) || fits(y, x, false);
  }

  const DEGREES = [      // level, how the general option is worded, and the short and long form of each degree
    [1, /^(high school|high school diploma|high school diploma or ged|high school or equivalent|ged)$/, {}],
    [2, /^associates?( degree)?$/, { aa: "associate of arts", as: "associate of science", aas: "associate of applied science" }],
    [3, /^bachelors?( degree)?$/, { ba: "bachelor of arts", bs: "bachelor of science", bsc: "bachelor of science", bba: "bachelor of business administration", bfa: "bachelor of fine arts", beng: "bachelor of engineering" }],
    [4, /^masters?( degree)?$/, { ma: "master of arts", ms: "master of science", msc: "master of science", mba: "master of business administration", med: "master of education", mfa: "master of fine arts", meng: "master of engineering" }],
    [5, /^(doctorate|doctoral|doctorate degree|doctoral degree)$/, { phd: "doctor of philosophy", jd: "juris doctor", md: "doctor of medicine" }],
  ];
  function degree(s) {
    const n = norm(s);
    for (const [rank, general, names] of DEGREES) {
      if (general.test(n)) return { rank, general };
      for (const [short, long] of Object.entries(names)) if (new RegExp(`^${short}\\b|^${long}\\b|\\b${long}$`).test(n)) return { rank, general, name: long };
    }
    return null;
  }
  const level = (s) => degree(s)?.rank ?? 0;

  /** What to type into a searchable list, best first. */
  function searches(value, kind) {
    if (kind !== "school") return [value];
    const telling = words(value).filter((w) => w.length > 3 && !/^(university|college|institute|school|state|technology)$/.test(w)).sort((a, b) => b.length - a.length);
    return [value, ...telling.slice(0, 2)];
  }

  const only = (options, fits) => { const hits = options.flatMap((o, i) => (fits(o) ? [i] : [])); return hits.length === 1 ? hits[0] : -1; };

  /** Position of the option that says the same thing as `value`, or -1. Never the closest guess. */
  function pick(options, value, kind) {
    if (kind === "school") return only(options, (o) => sameSchool(o, value));
    if (kind === "location") {
      const [city, state] = value.split(",").map(norm);
      return only(options, (o) => { const [c, ...rest] = o.split(",").map(norm); return c === city && !!state && rest.some((r) => (STATES[r] ?? r) === (STATES[state] ?? state)); });
    }
    if (kind === "degree" || kind === "highest") {
      const mine = degree(value);
      if (!mine) return only(options, (o) => norm(o) === norm(value));
      const exact = mine.name ? only(options, (o) => degree(o)?.name === mine.name) : -1;
      return exact >= 0 ? exact : only(options, (o) => mine.general.test(norm(o)));
    }
    if (kind === "month") return only(options, (o) => norm(o).replace(/^\d+ /, "") === norm(value) || norm(o) === norm(value).slice(0, 3));
    const same = (s) => {
      const n = norm(s).replace(/ ?\+\d+$/, "");        // "United States +1"
      if (kind === "state") { const t = n.replace(/^us /, ""); return STATES[t] ?? t; }
      return kind === "country" && US.includes(n) ? US[0] : n;
    };
    const hit = only(options, (o) => same(o) === same(value));
    if (hit >= 0 || !/^(yes|no)$/i.test(value)) return hit;
    // "No, I do not and will not require sponsorship" is a plain No. Anything with a condition is left alone.
    const start = new RegExp(`^${norm(value)} `);
    const near = only(options, (o) => start.test(norm(o)));
    return near >= 0 && !options.some((o) => norm(o) === norm(value)) && !/\b(but|however|with|without|if|unless|except|need|needs|only|unsure|not applicable)\b/.test(norm(options[near])) ? near : -1;
  }

  // ---------- remembering answers you gave on a form ----------

  const SSN = /(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)/;
  // Means nothing away from the question or page it was on.
  const VAGUE = /^(if (yes|no|so|not|other|applicable|any|you (answered|selected|chose|checked))\b.*|(please )?(explain|describe|specify|elaborate|list|provide details|tell us more)( (here|below|why|other|details))*|others?|details|(additional )?(comments?|information|details|notes?)|message|(your )?(answer|response)|anything else.*|(todays )?date|yes|no)$/;
  // Agreeing to something is a fresh decision each time.
  const AGREEING = /\b(i (understand|accept|have read|authorize)|receipt of|privacy|terms|opt in|text messages?)\b/;
  // The right answer may change from one employer to the next.
  const THIS_JOB = /\b(here|why|join|interest\w*|excit\w*|motivat\w*|refer\w*|hear|heard|this (role|position|job|company|team|opportunity|office|location)|our)\b/;
  const DEPENDS = /\b(country|state|location|city) (where|in which)\b|\b(position|role|job) is (located|based)\b/;
  const FIELDS = ["first_name", "last_name", "preferred_name", "email", "phone", "street", "city", "state", "zip", "country", "linkedin", "github", "website", "skills", "start_date", "pay", "heard_about"];
  const bare = (s) => s.toLowerCase().replace(/^\s*https?:\/\//, "").replace(/[^\p{L}\p{N}]/gu, "");
  const agrees = (saved, given, kind) => bare(saved) === bare(given) || (kind === "city" && norm(given).startsWith(`${norm(saved)} `)) || (!!kind && pick([given], saved, kind) === 0);

  /** Whether an answer now on a form is worth keeping for next time: { question, answer, field, why, keep }, or null.
      `field` is an empty profile box it belongs in. `why` is a reason to think twice, and then `keep` is false.
      `list` means it was picked rather than typed. `preset` means the form may have picked it by itself. */
  function learn(label, given, p, { place = {}, list = false, preset = false } = {}) {
    const q = norm(label), said = given.trim();
    if (!q || !bare(said) || label.length > 1000 || said.length > 10000 || PERSONAL.test(q) || AGREEING.test(q) || SSN.test(said) || VAGUE.test(q)) return null;
    const own = ownAnswer(label, p), a = answer(label, p, place), kind = BOXES.find(([, re]) => re.test(q))?.[0];
    if (kind === "cover_letter" || (kind === "country" && /^\+ ?\d+$/.test(said)) || [a.value, a.or].some((v) => v && agrees(v, said, a.kind))) return null;
    // Schools and jobs belong in their own part of the profile. The exception is a list that lacks your degree or subject.
    if (place.section && rowAnswer(q, p, place) && (place.row || !list || !a.value || !["degree", "subject"].includes(a.kind))) return null;
    const field = !own && !list && !place.section && said.length <= 300 && FIELDS.includes(kind) && !p[kind] ? kind : "";
    const short = (s) => (s.length > 80 ? `${s.slice(0, 80).trim()}…` : s);
    const why = own ? `Replaces "${short(own.answer)}"` : a.value ? `Your profile says "${short(a.value)}"`
      : !field && (DEPENDS.test(q) || ((THIS_JOB.test(q) || /\bus\b/.test(label)) && !/\bsponsor|\bauthori[sz]ed\b/.test(q))) ? "May only fit this job"
      : preset ? "The form may have picked this itself" : "";
    return { question: own?.question ?? label, answer: said, field, why, keep: !why };
  }

  /** The profile with answers the extension is still holding, for when JobHunter isn't open. */
  function withLearned(p, learned) {
    const next = { ...p, answers: [...p.answers] };
    for (const { question, answer, field } of learned) {
      if (field) { next[field] ||= answer; continue; }
      const at = next.answers.findIndex((a) => a.question === question);
      at < 0 ? next.answers.push({ question, answer }) : (next.answers[at] = { question, answer });
    }
    return next;
  }

  /** A value in the shape a box accepts, or null if it can't be. */
  function shape(value, type, max) {
    if (type === "number") return /^\$?\d[\d,]*(\.\d+)?$/.test(value.trim()) ? value.replace(/[$,\s]/g, "") : null;
    if (type === "date") return /^\d{4}-\d{2}-\d{2}$/.test(value.trim()) ? value.trim() : null;
    if (type === "url" && !/^https?:\/\//i.test(value)) value = `https://${value}`;
    return max > 0 && value.length > max ? null : value;
  }

  return { answer, learn, named, norm, pick, plain, sameSchool, searches, shape, stillThere, when, withLearned, SELF_ID };
})();
