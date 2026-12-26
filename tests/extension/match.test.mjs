// Run with: node --test tests/extension/match.test.mjs
// Most questions here are taken from real application forms.
import assert from "node:assert/strict";
import { test } from "node:test";
import "../../extension/match.js";
import "../../extension/policy.js";

const { answer, pick, shape } = globalThis.JobHunterMatch;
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
    "Emergency contact phone", "Twitter URL", "How did you hear about this job?", "GitHub URL", "From where do you intend to work?", "Are you currently located in the US?",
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
