// Decides which saved answer, if any, belongs in a box. It works on text only, so it can be tested without a browser.
// The rule throughout: leave a box empty rather than risk a wrong or untrue answer.
globalThis.JobHunterMatch = (() => {
  const norm = (s) => (s ?? "").toLowerCase().replace(/\((optional|required)\)/g, " ").replace(/['’.]/g, "").replace(/[^a-z0-9%$+]+/g, " ").replace(/\b(optional|required)$/, "").trim();

  // Only the person can answer or agree to these.
  const PERSONAL = /\b(gender|sex|race|racial|ethnic\w*|hispanic|latino|veteran|disab\w*|lgbt\w*|sexual|pronouns?|birth\w*|dob|age|social security|ssn|passport|password|signature|sign|certify|certif\w*|agree\w*|consent|acknowledge|confirm that|criminal|convict\w*|felony|clearance|18 years|captcha)\b/;
  const SELF_ID = /voluntary self[ -]identification|form cc-?305/i;

  const BOXES = [
    ["first_name", /^(legal |your )?(first|given) name( legal)?$/],
    ["last_name", /^(legal |your )?(last|family) name( legal)?$|^surname$/],
    ["preferred_name", /^preferred (first )?name$/],
    ["full_name", /^(your |legal |full |full legal )?name$/],
    ["email", /^(confirm )?(your )?e ?mail( address)?$/],
    ["phone", /^(your )?(mobile |cell |primary )?(tele)?phone( number)?$/],
    ["street", /^(street |home |mailing |current )?address( line 1)?$/],
    ["city", /^(current )?city$/],
    ["state", /^(current )?(state|state province|state region|state or province)$/],
    ["zip", /^(zip|postal)( ?code)?$|^postcode$|^zip postal code$/],
    ["country", /^(current )?country( of residence)?$|^what is your current country of residence$/],
    ["location", /^(current )?location( city)?$|^where are you (currently )?(located|based)$/],
    ["linkedin", /^(your )?linked ?in( profile)?( url| link)?$/],
    ["linkedin_or_website", /^linkedin or (personal )?website$/],
    ["github", /^(your )?github( profile)?( url| link)?$/],
    ["website", /^(your |personal |other )?(website|portfolio|website or portfolio|portfolio or website|personal site)( url| link)?$/],
    ["pay", /^(what (is|are) your )?(desired |expected )?(salary|pay|compensation)( expectations?| requirements?| range)?( for this (position|role|job))?$/],
    ["start_date", /^(what is your )?(earliest |desired |available |preferred |possible )*start date$|^date available$|^when (can|could) you start$/],
    ["employer", /^current (company|employer)$/],
    ["job_title", /^current (job )?title$/],
    ["school", /^(school|college|university|college or university)( name)?$/],
    ["skills", /^(key )?skills$/],
    ["cover_letter", /^cover letter( text)?$/],
  ];
  // Used only when a box has no label at all.
  const NAMES = { firstname: "first name", first_name: "first name", lastname: "last name", last_name: "last name", email: "email", phone: "phone",
    address: "address", street: "address", city: "city", state: "state", region: "state", zip: "zip", postcode: "zip", postal: "zip", country: "country" };
  const named = (s) => NAMES[(s ?? "").toLowerCase()] ?? "";

  const EDIT = "Edit this for the job";
  const UNSURE = "Read this one carefully";

  /** Questions with a Yes or No in the profile. `undefined` means the question isn't one of them. */
  function yesNo(raw, q, p) {
    const sponsor = /\bsponsor/.test(q);
    const mayWork = /\b(authorized|authorised|eligible|legally able|permitted|right) to work\b/.test(q);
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
    return undefined;
  }

  const present = (w) => w && (!w.end.trim() || /present|current|now/i.test(w.end));

  /** { value, check } for a box. `check` says why the person should look at it. `personal` is never filled in. */
  function answer(label, p) {
    const q = norm(label);
    if (!q) return {};
    if (PERSONAL.test(q)) return { personal: true };
    const own = p.answers.find((a) => a.answer.trim() && norm(a.question) === q);
    if (own) return { value: own.answer };
    const yn = yesNo(label, q, p);
    if (yn) return yn;
    const kind = BOXES.find(([, re]) => re.test(q))?.[0];
    const job = present(p.work[0]) ? p.work[0] : null;
    const special = {
      full_name: p.first_name && p.last_name ? `${p.first_name} ${p.last_name}` : "",
      location: [p.city, p.state].filter(Boolean).join(", "),
      linkedin_or_website: p.linkedin || p.website,
      employer: job?.employer ?? "", job_title: job?.title ?? "", school: p.education[0]?.school ?? "",
    };
    const value = kind ? special[kind] ?? p[kind] : "";
    if (!value) return {};
    return { kind, value, ...(kind === "cover_letter" ? { check: EDIT } : kind === "location" ? { check: "Make sure your city was accepted" } : {}) };
  }

  const STATES = Object.fromEntries(("AL Alabama,AK Alaska,AZ Arizona,AR Arkansas,CA California,CO Colorado,CT Connecticut,DE Delaware,DC District of Columbia,FL Florida,GA Georgia,HI Hawaii,ID Idaho,IL Illinois,IN Indiana,IA Iowa,KS Kansas,KY Kentucky,LA Louisiana,ME Maine,MD Maryland,MA Massachusetts,MI Michigan,MN Minnesota,MS Mississippi,MO Missouri,MT Montana,NE Nebraska,NV Nevada,NH New Hampshire,NJ New Jersey,NM New Mexico,NY New York,NC North Carolina,ND North Dakota,OH Ohio,OK Oklahoma,OR Oregon,PA Pennsylvania,PR Puerto Rico,RI Rhode Island,SC South Carolina,SD South Dakota,TN Tennessee,TX Texas,UT Utah,VT Vermont,VA Virginia,WA Washington,WV West Virginia,WI Wisconsin,WY Wyoming")
    .split(",").map((s) => [s.slice(0, 2).toLowerCase(), s.slice(3).toLowerCase()]));
  const US = ["united states", "united states of america", "usa", "us"];

  /** Position of the option that says the same thing as `value`, or -1. Never the closest guess. */
  function pick(options, value, kind) {
    const same = (s) => {
      const n = norm(s).replace(/ \+\d+$/, "");        // "United States +1"
      if (kind === "state") return STATES[n] ?? n;
      return kind === "country" && US.includes(n) ? US[0] : n;
    };
    const hits = options.map((o, i) => (same(o) === same(value) ? i : -1)).filter((i) => i >= 0);
    return hits.length === 1 ? hits[0] : -1;
  }

  /** A value in the shape a box accepts, or null if it can't be. */
  function shape(value, type, max) {
    if (type === "number") return /^\$?\d[\d,]*(\.\d+)?$/.test(value.trim()) ? value.replace(/[$,\s]/g, "") : null;
    if (type === "date") return /^\d{4}-\d{2}-\d{2}$/.test(value.trim()) ? value.trim() : null;
    if (type === "url" && !/^https?:\/\//i.test(value)) value = `https://${value}`;
    return max > 0 && value.length > max ? null : value;
  }

  return { answer, named, norm, pick, shape, SELF_ID };
})();
