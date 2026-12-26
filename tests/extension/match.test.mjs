// Run with: node --test tests/extension/match.test.mjs
// Most questions here are taken from real application forms.
import assert from "node:assert/strict";
import { test } from "node:test";
import "../../extension/match.js";
import "../../extension/policy.js";

const { answer, learn, pick, sameSchool, searches, shape, stillThere, when, withLearned } = globalThis.JobHunterMatch;
const { blocked, isFormSite } = globalThis.JobHunterPolicy;
const P = { first_name: "Jordan", last_name: "Lee", preferred_name: "Jo", email: "jordan@example.com", phone: "555-0100", street: "1 Main St", city: "Madison",
  state: "WI", zip: "53703", country: "United States", linkedin: "linkedin.com/in/jordan", github: "", website: "jordan.example", skills: "SQL",
  work_authorized: "Yes", needs_sponsorship: "No", start_date: "Two weeks after an offer", pay: "$60,000 to $70,000", relocate: "Yes", travel: "Maybe", cover_letter: "Dear team",
  work: [{ employer: "Acme", title: "Analyst", end: "Present" }], education: [{ school: "UW-Madison" }],
  answers: [{ question: "Why do you want this job?", answer: "I like data." }, { question: "Gender", answer: "x" }] };
const val = (q, p = P) => answer(q, p).value;

test("boxes get the right detail, however the label is written", () => {
  for (const [label, want] of [["First Name *", "Jordan"], ["Legal first name", "Jordan"], ["Last Name", "Lee"], ["Name", "Jordan Lee"], ["Full name ✱", "Jordan Lee"],
    ["Preferred First Name", "Jo"], ["Email Address*", P.email], ["Phone Number", P.phone], ["Address (Optional)", P.street], ["State/Province", "WI"], ["Postal", P.zip],
    ["LinkedIn Profile URL:*", P.linkedin], ["LinkedIn or Website Optional", P.linkedin], ["Portfolio URL", P.website], ["Other website", P.website],
    ["Desired salary*", P.pay], ["What is your desired compensation for this position? ✱", P.pay], ["Earliest start date?*", P.start_date],
    ["Current company", "Acme"], ["College or University*", "UW-Madison"], ["Why do you want this job", "I like data."]]) assert.equal(val(label), want, label);
});

test("similar-looking boxes are left alone", () => {
  for (const label of ["Company name", "Who referred you to this position? Enter their first and last name here.", "If you were referred by one of our current employees, please list their name:",
    "Emergency contact phone", "Twitter URL", "How did you hear about this job?", "GitHub URL", "From where do you intend to work?", "Have you previously worked for Acme?", "Twitter", "Home Address Line 2",
    "Please list the state that you plan to be physically located in while employed with our company?"]) assert.equal(val(label), undefined, label);
});

test("work authorization and sponsorship", () => {
  for (const q of ["Are you legally authorized to work in the United States for our Company?*", "Are you legally eligible to work in the United States?"]) assert.equal(val(q), "Yes", q);
  for (const q of ["Do you now, or will you in the future, require sponsorship for employment visa status (e.g. H-1B)?", "Will you now or in the future require sponsorship for a visa to remain in your current location?",
    "Do you currently require the company's sponsorship or need the company's assistance to obtain or maintain authorization to work legally?"]) assert.equal(val(q), "No", q);
});

test("combined, negative or non-US work questions are left to the person", () => {
  for (const q of ["Candidates must be authorized to work in the U.S. without current or future sponsorship by Acme. Are you legally authorized to work in the U.S.?",
    "Are you authorized to work in the United States without sponsorship?", "Are you authorized to work in the country for which you applied?", "Are you authorized to work in Canada?",
    "Are you authorized to work for us?", "Are you authorized to work in the US for any employer?", "Are you not authorized to work in the US?"]) {
    assert.equal(val(q), undefined, q); assert.ok(answer(q, P).check, q);
  }
  const needs = { ...P, needs_sponsorship: "Yes" };
  assert.equal(val("Do you currently require sponsorship?", needs), undefined);
  assert.equal(val("Do you now or will you in the future require sponsorship?", needs), "Yes");
});

test("relocating and traveling: only the general question", () => {
  assert.equal(val("Are you willing to relocate?"), "Yes");
  assert.equal(val("Are you willing to travel?"), "Maybe");
  for (const q of ["Are you currently based in or willing to relocate to LA or NY for this position?", "Are you willing to travel up to 75%?",
    "At this time we don't provide relocation. This is a hybrid role. Are you able to commute to the office 3+ days a week?"]) assert.equal(val(q), undefined, q);
});

test("personal and legal questions are never answered, even with a saved answer", () => {
  for (const q of ["Gender", "Race/Ethnicity", "Are you Hispanic/Latino?", "Veteran Status", "Disability Status*", "Pronouns", "Date of birth", "Are you 18 years of age or older?", "Signature",
    "I certify that all statements are true", "I agree to the privacy policy", "Do you currently hold an active security clearance?", "Have you ever been convicted of a felony?", "Social Security Number"])
    assert.deepEqual(answer(q, P), { personal: true }, q);
});

test("blank details give no answer", () => {
  const blank = { ...P, work_authorized: "", first_name: "", work: [], education: [] };
  for (const q of ["Are you authorized to work in the US?", "First name", "Name", "Current company", "School"]) assert.ok(!val(q, blank), q);
  assert.ok(!val("Current company", { ...P, work: [{ employer: "Old Co", title: "", end: "05/2024" }] }));
});

test("options must say the same thing", () => {
  assert.equal(pick(["No answer", "Yes", "No"], "Yes"), 1);
  assert.equal(pick(["Yes, with sponsorship", "Yes, without sponsorship", "No"], "Yes"), -1);
  assert.equal(pick(["Yes", "No"], "Maybe"), -1);
  assert.equal(pick(["Select...", "Washington", "Wisconsin"], "WI", "state"), 2);
  assert.equal(pick(["United Kingdom +44", "United States +1"], "USA", "country"), 1);
});

const S = { ...P, heard_about: "Indeed", work: [{ employer: "Acme", title: "Analyst", location: "Madison, WI", start: "06/2023", end: "", current: true, description: "Reports" }],
  education: [{ school: "UW-Madison", degree: "B.S.", subject: "Data Science", start: "09/23", end: "05/99" }] };

test("the same detail, asked in other words", () => {
  for (const [q, want] of [["U.S. State of Residence *", "WI"], ["Which U.S. State or Canadian Province do you reside in?", "WI"], ["What's your postal code?", "53703"], ["What country are you based in?", "United States"],
    ["Are you currently located in the US?", "Yes"], ["What is your legal first name?", "Jordan"], ["Most recent employer", "Acme"], ["What are your base salary expectations for this position?", P.pay], ["Please provide your LinkedIn URL", P.linkedin],
    ["How did you hear about this job?*", "Indeed"], ["How did you first learn about Affirm as an employer?", "Indeed"], ["Field of Study", "Data Science"], ["Degree", "B.S."]]) assert.equal(answer(q, S).value, want, q);
  assert.equal(answer("Are you currently located in the US?", { ...S, country: "Canada" }).value, "No");
  assert.equal(answer("Are you currently located in the US?", { ...S, country: "" }).value, undefined);
  assert.equal(answer("If you do require sponsorship for work authorization, please list the type of support you need", S).value, undefined);
  assert.equal(answer("Please tell us: why do you want this job?", S).value, undefined);
});

test("rows of schools and jobs", () => {
  const edu = (q, row = 0) => answer(q, S, { section: "education", row }).value, job = (q, row = 0) => answer(q, S, { section: "work", row }).value;
  assert.deepEqual(["School*", "Degree", "Discipline", "Start date month", "Start date year"].map((q) => edu(q)), ["UW-Madison", "B.S.", "Data Science", "September", "2023"]);
  assert.deepEqual(["Company name*", "Title*", "Start date month*", "Start date year*", "End date year*", "Location"].map((q) => job(q)), ["Acme", "Analyst", "June", "2023", undefined, "Madison, WI"]);
  assert.equal(edu("School", 1), undefined);
  for (const q of ["Name", "Phone number", "City"]) assert.equal(job(q), undefined, q);
  assert.equal(job("Are you legally authorized to work in the United States?"), "Yes");
  assert.ok(answer("What's your highest level of education completed?", { ...S, education: [{ ...S.education[0], end: "" }] }, { section: "education", row: 0 }).check);
});

test("the current job is the one marked current, wherever it is in the list", () => {
  const old = { employer: "Old Co", title: "Clerk", start: "2019", end: "05/2024", current: false }, now = S.work[0];
  const p = { ...S, work: [old, now] };
  assert.deepEqual(["Current company", "Current title", "Most recent employer", "Are you currently employed?"].map((q) => answer(q, p).value), ["Acme", "Analyst", "Acme", "Yes"]);
  for (const work of [[old], [{ ...old, end: "" }], []]) for (const q of ["Current company", "Current title", "Are you currently employed?"]) assert.ok(!answer(q, { ...S, work }).value, q);
  assert.equal(answer("Most recent employer", { ...S, work: [old] }).value, "Old Co");
  assert.equal(answer("Current company", { ...S, work: [{ ...old, end: "Present", current: undefined }] }).value, "Old Co");      // saved before there was a flag
});

test("I currently work here: ticked only for a current job", () => {
  const at = { section: "work", row: 0 }, gone = { ...S, work: [{ ...S.work[0], end: "05/2024", current: false }] };
  for (const q of ["Current role", "I currently work here", "Currently work here", "I am currently working in this role"]) { assert.ok(stillThere(q, S, at), q); assert.ok(!stillThere(q, gone, at), q); }
  assert.ok(!stillThere("Current role", S, {}) && !stillThere("Current role", S, { section: "work", row: 1 }) && !stillThere("Current role", S, { section: "education", row: 0 }));
  for (const q of ["I agree", "I certify that I currently work here", "May we contact your current employer?", "I do not currently work here"]) assert.ok(!stillThere(q, S, at), q);
  assert.deepEqual(answer("End date month*", S, at), { now: true });
  assert.equal(answer("End date year*", gone, at).value, "2024");
});

test("education still in progress isn't called completed", () => {
  const now = new Date().getFullYear(), at = (end) => ({ ...S, education: [{ ...S.education[0], end }] });
  assert.equal(answer("What is your highest level of education completed?", at(`05/${now + 1}`)).value, undefined);
  assert.equal(answer("What is your highest level of education completed?", at("")).value, undefined);
  assert.equal(answer("What is your highest level of education completed?", at("05/2020")).value, "B.S.");
  assert.equal(answer("What is your expected graduation date?", at("05/2027")).value, "May 2027");
});

test("dates are read only when they're clear", () => {
  const now = new Date(2026, 11, 26);
  for (const [t, y, m] of [["09/23", 2023, 9], ["05/27", 2027, 5], ["6/2023", 2023, 6], ["2023-09", 2023, 9], ["Sept 2023", 2023, 9], ["2023", 2023, 0], ["06/98", 1998, 6]]) assert.deepEqual(when(t, now), { month: m, year: y }, t);
  for (const t of ["", "Present", "13/2023", "soon", "Foo 2023"]) assert.equal(when(t, now), null, t);
});

test("schools match by name, never by a lookalike", () => {
  for (const [a, b] of [["UW-Madison", "University of Wisconsin - Madison"], ["University of Wisconsin-Madison", "University of Wisconsin - Madison"], ["UC Berkeley", "University of California, Berkeley"], ["UT Austin", "The University of Texas at Austin"],
    ["Georgia Institute of Technology", "Georgia Institute of Technology (GT)"]]) assert.ok(sameSchool(a, b), a);
  for (const [a, b] of [["UW-Madison", "James Madison University"], ["UW-Madison", "University of Wisconsin - Milwaukee"], ["University of Wisconsin", "University of Wisconsin - Madison"], ["UM", "University of Miami"], ["MIT", "Manipal Institute of Technology"],
    ["Washington University", "University of Washington"]]) assert.ok(!sameSchool(a, b), `${a} / ${b}`);
  assert.deepEqual(searches("UW-Madison", "school"), ["UW-Madison", "madison"]);
  assert.equal(pick(["James Madison University", "University of Wisconsin - Madison"], "UW-Madison", "school"), 1);
});

test("degrees, months and cities as each site lists them", () => {
  const list = ["High School", "Associate's Degree", "Bachelor's Degree", "Master's Degree", "Master of Business Administration (M.B.A.)", "Doctor of Philosophy (Ph.D.)", "Other"];
  for (const [mine, want] of [["B.S.", 2], ["BA", 2], ["Bachelor of Science", 2], ["MBA", 4], ["M.S.", 3], ["PhD", 5], ["Certificate", -1]]) assert.equal(pick(list, mine, "degree"), want, mine);
  assert.equal(pick(["Bachelor of Arts", "Bachelor of Science"], "B.S.", "degree"), 1);
  assert.equal(pick(["Bachelor of Arts", "Bachelor of Fine Arts"], "B.S.", "degree"), -1);
  assert.equal(pick(["Aug", "Sep", "Oct"], "September", "month"), 1);
  assert.equal(pick(["08 - August", "09 - September"], "September", "month"), 1);
  assert.equal(pick(["Madison, Wisconsin, United States", "Madison, Virginia, United States"], "Madison, WI", "location"), 0);
  assert.equal(pick(["Madison, WI, USA"], "Madison, WI", "location"), 0);
  assert.equal(pick(["Madison, AL, USA", "Madisonville, WI, USA"], "Madison, WI", "location"), -1);
  assert.equal(pick(["(US) Washington", "(US) Wisconsin"], "WI", "state"), 1);
  assert.equal(pick(["Afghanistan+93", "United States+1"], "United States", "country"), 1);
});

test("a longer Yes or No counts only when it adds no condition", () => {
  assert.equal(pick(["Yes, I currently need visa sponsorship", "Yes, I may need it later", "No, I do not and will not require sponsorship", "I am unsure"], "No"), 2);
  assert.equal(pick(["Yes", "No, but I may later"], "No"), -1);
  assert.equal(pick(["Yes, no restriction.", "Yes, but I will need sponsorship", "No"], "Yes"), -1);
});

test("values fit the box", () => {
  assert.equal(shape("$60,000", "number"), "60000");
  assert.equal(shape("$60,000 to $70,000", "number"), null);
  assert.equal(shape("Two weeks after an offer", "date"), null);
  assert.equal(shape("linkedin.com/in/x", "url"), "https://linkedin.com/in/x");
  assert.equal(shape("abcdef", "text", 3), null);
});

test("stays off where it isn't allowed", () => {
  for (const u of ["https://www.linkedin.com/jobs/view/1", "https://smartapply.indeed.com/x", "https://www.glassdoor.com/x", "https://my.greenhouse.io/x", "https://acme.wd5.myworkdayjobs.com/x", "about:blank", "chrome://extensions"]) assert.ok(blocked(u), u);
  for (const u of ["https://jobs.lever.co/acme/1/apply", "https://careers.acme.com/apply", "https://notlinkedin.com/x"]) assert.equal(blocked(u), "", u);
  assert.ok(isFormSite("https://acme.applytojob.com/apply/x") && !isFormSite("https://applytojob.com.evil.test/"));
});

test("new answers are offered, with a warning when they may not carry over", () => {
  const kept = (q, a, p = P, more) => learn(q, a, p, more);
  assert.deepEqual(kept("Have you used Salesforce?", "Yes", P, { list: true }), { question: "Have you used Salesforce?", answer: "Yes", field: "", why: "", keep: true });
  for (const q of ["Are you based in Chicago or willing to relocate there?", "Do you now or in the future need sponsorship to work for any employer?", "Are you legally authorized to work in Canada?"])
    assert.equal(kept(q, "No", P, { list: true })?.keep, true, q);
  for (const q of ["Have you worked here before?", "Why Acme?", "What interests you about this role?", "Have you ever applied to our company?", "Would you like to tell us about a project?", "Who referred you?", "Are you legally authorized to work in the country where this position is located?"])
    assert.equal(kept(q, "Yes")?.why, "May only fit this job", q);
  assert.match(kept("Why do you want this job?", "Other words").why, /^Replaces "I like data."/);
  assert.equal(kept("Please, why do you want this job", "Other words").question, "Why do you want this job?");      // updates the saved one
  assert.match(kept("Desired salary", "$90,000").why, /^Your profile says "\$60,000/);
  assert.equal(kept("Current shift", "Day", P, { list: true, preset: true }).keep, false);
});

test("answers already saved, too vague or too personal aren't offered", () => {
  for (const [q, a, more] of [["First name", "jordan"], ["Phone", "(555) 0100"], ["LinkedIn profile", "https://linkedin.com/in/jordan"], ["State", "Wisconsin", { list: true }],
    ["City", "Madison, Wisconsin, United States", { list: true }], ["Country", "United States +1", { list: true }], ["Country", "+ 1", { list: true }], ["Why do you want this job?", "I like data."],
    ["Will you require sponsorship for this role?", "No"], ["Gender", "Woman"], ["Are you 18 years or older?", "Yes"], ["I agree to the terms", "Yes"], ["Social Security Number", "1"], ["I understand that Acme may use AI tools", "Yes"], ["Would you like to opt-in to receiving text messages?", "Yes"], ["Please confirm receipt of the privacy notice", "Confirmed"], ["Tax number", "123-45-6789"],
    ["If yes, please explain", "x"], ["Please specify", "x"], ["Additional information", "x"], ["Today's date", "2026-12-26"], ["Cover letter", "x"], ["", "x"], ["Used SQL?", "  "], ["Used SQL?", "-"],
    ["Title", "Clerk", { place: { section: "work", row: 0 } }], ["School", "MIT", { place: { section: "education", row: 0 }, list: true }]])
    assert.equal(learn(q, a, P, more), null, q);
  assert.equal(learn("Used SQL?", "是", P)?.answer, "是");
});

test("an empty profile box is filled from what you typed", () => {
  assert.equal(learn("GitHub URL", "github.com/jo", P).field, "github");
  assert.equal(learn("How did you hear about Acme?", "Indeed", P).keep, true);
  assert.equal(learn("How did you hear about Acme?", "Job board", P, { list: true }).field, "");
});

test("a list that lacks your subject uses the one you chose, only when yours isn't there", () => {
  const p = { ...P, education: [{ school: "UW", subject: "Data Science" }, { school: "MATC", subject: "Art" }] }, place = { section: "education", row: 0 };
  const item = learn("Discipline", "Computer Science", p, { place, list: true });
  assert.match(item.why, /Data Science/);
  assert.equal(item.keep, false);
  const next = withLearned(p, [item]);
  assert.deepEqual(answer("Discipline", next, place), { kind: "subject", value: "Data Science", or: "Computer Science" });
  assert.deepEqual(answer("Discipline", next, { section: "education", row: 1 }), { kind: "subject", value: "Art" });
  assert.equal(learn("Discipline", "Computer Science", next, { place, list: true }), null);
  assert.equal(learn("Discipline", "Statistics", p, { place }), null);        // typed, so it belongs in the profile
});

test("answers held by the extension are used right away", () => {
  const next = withLearned(P, [{ question: "Used SQL?", answer: "Yes", field: "" }, { question: "Why do you want this job?", answer: "New", field: "" }, { question: "GitHub", answer: "gh", field: "github" }, { question: "Pay", answer: "$1", field: "pay" }]);
  assert.deepEqual([val("Used SQL", next), val("Why do you want this job?", next), val("GitHub", next), val("Desired pay", next)], ["Yes", "New", "gh", P.pay]);
  assert.equal(P.answers.length, 2);        // the original isn't changed
});
