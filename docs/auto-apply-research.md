# Applying to jobs from inside JobHunter: what is possible and what the rules say

Research date: 2026-12-26. This is general research, not legal advice.

How to read this file:
- Text in quote blocks was copied from a page opened on the research date, unless marked otherwise.
- Lines marked **Our reading** are interpretation, not something a source says.
- Listing counts come from 2,203 listings collected on the research date: 1,036 Glassdoor, 145 LinkedIn, 1,022 Indeed. Percentages and coverage figures are estimates.
- "ATS" means applicant tracking system: the software an employer uses to take applications, such as Greenhouse or Workday.

## 1. Short answer

**Can the app silently send applications for the user? Not safely, and not through any official route.**
- The official "submit an application" APIs we checked need a key from the employer or an approved partnership. A free tool for job seekers cannot realistically get those.
- Sending without a key means a robot filling in the public web form. That works some of the time, but CAPTCHAs, logins and unusual questions stop it.

**Does it break terms of service? It depends on the site.**
- **Indeed: yes.** Its terms ban automating the Indeed Apply process, and submitting applications by automated means.
- **LinkedIn: yes.** It bans bots, and also browser extensions that automate or change its pages. Accounts can be restricted.
- **Glassdoor: very likely yes.** We could not open the current terms (the site blocked us).
- **Employers' own application pages (Greenhouse, Lever, Ashby, Workday and so on): mostly unclear.** We found few rules written for applicants. GovernmentJobs.com does ban automatic tools. Having no rule is not the same as having permission.

**What we recommend:** the app prepares everything, and the user checks it and clicks Submit.
1. Save a profile, resume and common answers on the user's computer. Show them next to every job, ready to copy.
2. For Greenhouse, Lever, Ashby, Workable and JazzHR, show the employer's real form *inside the app*. We tested this and all five loaded. The user stays in the app.
3. Later, fill in the form in a visible browser window. The user reviews it, solves any CAPTCHA, and clicks Submit.
4. Never automate Indeed, LinkedIn or Glassdoor pages. Just open them.

**The biggest limit:** 1,181 of the 2,203 listings (54%) link to Glassdoor or LinkedIn. For those, the best the app can do today is prepare the answers and open the page.

**Something to know now:** the app's existing searches also appear to conflict with the terms of Indeed, LinkedIn and probably Glassdoor. See section 4.

## 2. Site by site

"Risk" is our judgement of filling in or sending applications by software on that site.

| Site | Listings | Official way to submit | Who can use it | What the terms say about automation | Risk |
|---|---:|---|---|---|---|
| Glassdoor | 1,036 | None found for job seekers | n/a | Current page blocked. Older terms ban automated agents | High |
| LinkedIn | 145 | Apply Connect | LinkedIn partners (ATS companies) | Bans bots and page-changing extensions | High |
| Indeed (stays on indeed.com) | 38 | Indeed Apply | ATS partners, employers, agencies and platforms | Bans automated applications by name | High |
| Workday | 274 | Recruiting web service (from a vendor's guide, not Workday's own documentation) | Employer sets up access | Website terms ban apps used without consent, but may not cover employers' job sites | Medium |
| Avature | 47 | Not checked | Not checked | Company website terms only. No bot rule for applicants found | Unclear |
| amazon.jobs | 40 | None found | n/a | Terms could not be read | Unclear |
| Greenhouse | 37 | Job Board API | Employer's key. Partner sign-up is paused | MyGreenhouse accounts ban automated use. No rule found for the ordinary form | Low to medium |
| Lever | 33 | Postings API | Employer's key | Terms are for employers. No applicant rule found | Low to medium |
| ADP | 29 | Job application API | Not confirmed for outsiders | Bans some uses of client and employee logins by others | Medium |
| Ashby | 28 | `applicationForm.submit` | Employer's key with write permission | Terms are for employers. No applicant rule found | Low to medium |
| Oracle Recruiting | 27 | REST resource exists | Parts are marked "only for Oracle internal use" | Oracle.com terms apply to Oracle's own jobs. Employers' sites not confirmed | Unclear |
| Dayforce | 26 | For external job boards, if the employer turns it on (search result only) | Job board partners | Not found | Unclear |
| Rippling | 26 | Not confirmed | Not confirmed | No applicant terms found | Unclear |
| Taleo (Oracle) | 26 | Not checked | Not checked | Not confirmed | Unclear |
| JazzHR | 21 | API exists | Employer's key | Terms page not found | Low to medium |
| SmartRecruiters | 15 | Application API | "customers and partners" | Candidate terms ban sharing your login. No clear ban on form filling | Low to medium |
| Appcast | 15 | n/a (it forwards to another site) | n/a | Not checked | n/a |
| Paylocity | 14 | None found | n/a | Not confirmed | Unclear |
| BambooHR | 14 | Create Candidate API | Caller needs access to the employer's ATS settings | Terms are for employers | Low to medium |
| Paycom | 13 | Not checked | Not checked | Not checked | Unclear |
| GovernmentJobs.com | 13 | None found | n/a | Bans robots and any "automatic device" | High |
| ClearCompany | 10 | Not checked | Not checked | Not checked | Unclear |
| Workable | 8 | Create Candidate API | Employer's token | No bot rule found in the main terms. Has bot detection | Low to medium |
| Jobvite | 7 | Not confirmed | Not confirmed | Website terms ban scraping | Unclear |
| Other sites linked from Indeed | 261 | Varies | Varies | Not checked | Unclear |

### Can the app read the questions without a key?

| ATS | Public questions? | What we saw |
|---|---|---|
| Greenhouse | **Yes** | Adding `?questions=true` to the public job address returned every question, whether it is required, and the answer choices |
| Lever | No | Lever's documentation says its API does not "Expose custom questions". They are visible only on the form page |
| Ashby | No | The public listing has a link to the form, but no questions. The API that returns the form needs a key |
| SmartRecruiters | No | The screening-question API needs authentication |
| Workable, Workday and others | Not confirmed | We did not find a public question feed |

### Official programs that could change this

- **Workday Candidate Profile.** Announced 13 October 2026. People save their details once and reuse them at any employer that uses Workday, signing in with an email and a one-time code. Workday expects to release it in "early calendar year 2027". This is the most useful development for this app, because Workday is the largest single ATS in the listings. ([Workday](https://newsroom.workday.com/2026-10-13-New-Workday-Candidate-Profile-Lets-Job-Seekers-Save-Their-Information-Once-and-Use-It-Every-Time-They-Apply-Through-Workday))
- **MyGreenhouse.** Greenhouse's own free account can already autofill applications at any employer that uses Greenhouse. ([Greenhouse FAQ](https://support.greenhouse.io/hc/en-us/articles/43418495049499-MyGreenhouse-FAQ-for-Candidates))
- **Open Job Context Protocol (OJCP).** A proposed open standard that would let software agents apply to jobs officially. Its author says the steering committee includes Workday. It is early, and we found no sign that applicants can use it at the big ATSs yet. ([AAIF blog, written by the draft's author](https://aaif.io/blog/agents-are-applying-for-jobs-building-an-open-protocol-for-hiring))
- **Greenhouse partner program.** Paused: "Applications are currently paused and we are not accepting new applications at this time." ([Greenhouse](https://www.greenhouse.com/integration-partner))

## 3. The ways to do it

| Approach | Stays in the app? | How reliable? | What blocks it | Terms and ban risk |
|---|---|---|---|---|
| a. Official APIs | Yes | High | Needs each employer's key or a partnership | None if approved, but not available to us |
| b. Robot fills and submits | Yes | Low to medium | CAPTCHA, logins, emailed codes, custom questions | High on Indeed and LinkedIn. Unclear elsewhere |
| **c. Robot fills, user reviews and submits** | Nearly (a second window opens) | Medium | Forms change, some fields are missed | Lower, but not zero |
| d. Browser extension that autofills | No (works on the employer's page) | Medium to good | Must be installed and kept up to date per ATS | Banned on LinkedIn. Unclear on ATS pages |
| **e. Show the real form inside the app** | **Yes** | Good where allowed | Many sites refuse to be framed. The app cannot type into the form | Low: a person fills it in |
| f. Apply by email | Yes | Good where offered | Very few listings offer it | Low |
| **g. Prepare everything, open the page** | No | **Very high** | Nothing | **Lowest** |
| h. Paid apply services | Yes | Varies | Cost. Sends the resume to another company | Same as b, and the user's account carries the risk |

### a. Official APIs

They exist, but they are built for employers.
- **Greenhouse:** "Only the application submission endpoint" needs a key. The key comes from the employer's account. ([docs](https://docs.greenhouse.io/job-board.html))
- **Lever:** "To use the POST API, you need an API key, which a Super Admin of your account can generate". ([docs](https://raw.githubusercontent.com/lever/postings-api/master/README.md))
- **Ashby:** "Requires the candidatesWrite permission." ([docs](https://developers.ashbyhq.com/reference/applicationformsubmit))
- **SmartRecruiters:** "All endpoints are protected". ([docs](https://developers.smartrecruiters.com/docs/application-api))
- **Workable:** needs a token with the scope `w_candidates`. ([docs](https://workable.readme.io/reference/job-candidates-create))
- **BambooHR:** "The authenticated caller must have access to ATS settings." ([docs](https://documentation.bamboohr.com/reference/create-candidate))
- **LinkedIn Apply Connect:** "an integration between applicant tracking system (ATS) and LinkedIn". It brings applications into an ATS. It does not let a job seeker's tool send them. ([docs](https://learn.microsoft.com/en-us/linkedin/talent/apply-connect/apply-connect-overview?view=li-lts-2026-11))
- **Indeed Apply:** has guides for ATS partners, direct employers, and agencies or third-party platforms. None is for a job seeker's own tool. ([docs](https://docs.indeed.com/indeed-apply/))

### b. A robot that submits by itself

A tool such as Playwright opens a browser, fills in the form and presses Submit.

The best evidence is AIHawk, a free open-source tool that does this now. Its own test notes (November 2026) show the limits:
- It has sent real applications on Greenhouse, Lever and Ashby. The notes add: "Treat it as "it can send", not "it sends reliably"."
- On JazzHR and BambooHR, "reCAPTCHA did not pass with a click on 5 postings". Later test runs on demo job boards did go through.
- Workday "Needs an account on each company's site."
- One application took between 3 and 27 minutes. ([AIHawk site notes](https://raw.githubusercontent.com/feder-cr/Jobs_Applier_AI_Agent_AIHawk/main/docs/sites.md))

We saw CAPTCHA code on the sample Greenhouse, Lever, Ashby, Workable and JazzHR pages. Solving or dodging CAPTCHAs by software should be ruled out.

### c. A robot that fills, while the user reviews and submits

The same technique, but it stops before Submit. The browser window is visible. The user checks every answer, handles any CAPTCHA or login, and clicks Submit.

This removes the worst problems: wrong answers sent by accident, legal statements nobody read, and CAPTCHA avoidance. It still needs upkeep for each ATS, because forms change.

**Our reading:** this is much closer to a password manager filling a form than to a bot. But terms that ban all automated access do not make an exception for it.

### d. A browser extension

This is how Simplify Copilot works. An extension runs in the user's normal browser, where they are already logged in. It is the smoothest option on employers' pages.

Costs: it is a second product to build, install and update. Publishing on the Chrome Web Store requires a developer account and a one-time fee ([Chrome](https://developer.chrome.com/docs/webstore/register)). It must stay switched off on LinkedIn, which bans extensions that change or automate its pages.

### e. Showing the real form inside the app

A web page can display another page in a frame, unless that site forbids it. We checked one real page per site for the headers that forbid framing. We then loaded six of them in a frame on a local test page. Nothing was filled in or sent.

| Site | Header result | Loaded in our test? |
|---|---|---|
| Greenhouse (hosted form) | No restriction | **Yes** |
| Lever | No restriction | **Yes** |
| Ashby | `frame-ancestors *` (anyone may frame it) | **Yes** |
| Workable | No restriction | **Yes** |
| JazzHR | No restriction | **Yes** |
| ADP | No restriction | Not tested |
| Workday | `X-Frame-Options: DENY` | **No, refused** |
| Amazon | `DENY` | Not tested, expected to fail |
| SmartRecruiters, GovernmentJobs.com, Avature, Taleo | Same site or named sites only | Not tested, expected to fail |
| Indeed, LinkedIn | Same site only (Indeed's header came from an error page) | Not tested, expected to fail. Both also ban framing in their terms |

Limits to know:
- We did not test *sending* an application from inside a frame. The CAPTCHA or cookies could behave differently.
- For security, the app cannot read or type into the framed form. The user copies answers across, or attaches the resume by hand.
- Greenhouse links often lead to the employer's own website instead. The one short link we followed did. Those pages may not allow framing.
- This is not an officially supported use for a job seeker's app. Greenhouse offers an embedded form, but for *employers'* own sites. Lever's documentation says its API does not "Provide an iframe view for job detail pages or for application forms", and tells employers to send applicants to its hosted page. (An iframe is a frame.) Lever's page loads in a frame today, but Lever could block that at any time. We found no rule against it for these five sites, and no permission either.

### f. Applying by email

Rare. We checked 86 listings saved on this computer. 27 contained an email address, but almost all were for disability accommodations or general questions. Only 3 invited applications by email, and 2 of those looked like the same ad. The app could open a ready-written email for the user to check and send.

### g. Prepare everything and open the page

The app shows saved answers with copy buttons, keeps the resume file at hand, and opens the listing. It works for every listing, breaks no rule about automated applying that we found, and needs almost no upkeep.

### h. Paid services

- **Skyvern** sells an "apply" API: send a job link and a resume link, and its browser fills in and submits the form. Plans start at $29 a month and include a CAPTCHA solver. ([pricing](https://www.skyvern.com/pricing), [guide by the vendor](https://www.skyvern.com/blog/job-application-automation-api/))
- **LoopCV** advertises a tool for AI assistants to "trigger an automated application on behalf of an authenticated user". It is in beta, with a waiting list. ([vendor page](https://www.loopcv.pro/developers/))

These do not have special permission from the ATSs that we could find. They run approach b on someone else's computers. They cost money and need the user's resume, which goes against how JobHunter works today.

## 4. What the terms actually say

### Indeed

Page: [indeed.com/legal](https://www.indeed.com/legal). Shown as "Last Updated: September 29, 2026". Binds anyone who uses the site, including job seekers.

From the job seeker terms, under applying to jobs:

> Use of any automation, scripting, or bots to automate the Indeed Apply process outside of Indeed’s official vendors and tooling is prohibited.

From the general list of things users must not do:

> Submit job applications or other User Content by automated means, in bulk or otherwise, other than by automated tools that the Site explicitly offers or that have been otherwise agreed to in writing with Indeed;

> Use any automated system (bots, scrapers, spiders, AI or Agentic AI) to access, data-mine, or submit content to the Site, in bulk or otherwise, without Indeed’s express written permission (we conditionally grant permission to crawl the Site solely as outlined in our robots.txt file).

Framing Indeed's pages is banned too:

> Modify, adapt, translate, reformat, resell, frame, or reverse engineer any portion of the Site;

The stated consequence:

> Indeed may, in its sole discretion, disable any account or restrict your ability to use all or parts of the Site, for any reason or no reason without notice.

Indeed's [job seeker guidelines](https://in.indeed.com/help/job-seekers/articles/360028540531-indeed-jobseeker-guidelines?hl=en&co=IN) (India help site, no date shown, read through a page-reading tool) say the same more simply: "Do not use third-party bots or other automated tools to apply for jobs."

Indeed also warns that when you leave for another site, that site's terms apply: "By leaving Indeed for a third-party site, you accept their terms."

**Our reading:** this bans automating the 38 listings that stay on Indeed. It does not obviously cover the 984 that go to an employer's own page.

### LinkedIn

Page: [User Agreement](https://www.linkedin.com/legal/user-agreement), "Effective on November 3, 2025". Binds members and visitors. Users agree they will not:

> Use bots or other unauthorized automated methods to access the Services, add or download contacts, send or redirect messages, create, comment on, like, share, or re-share posts, or otherwise drive inauthentic engagement;

> Develop, support or use software, devices, scripts, robots or any other means or processes (such as crawlers, browser plugins and add-ons or any other technology) to scrape or copy the Services, including profiles and other data from the Services;

> Overlay or otherwise modify the Services or their appearance (such as by inserting elements into the Services or removing, covering, or obscuring an advertisement included on the Services);

Sharing logins is banned as well: "use or attempt to use another’s account (such as sharing log-in credentials or copying cookies)".

The word "Develop" matters. The rule covers people who *build* such tools, not only people who use them.

The help page [Prohibited software and extensions](https://www.linkedin.com/help/linkedin/answer/a1341387) ("Last updated: 3 weeks ago") covers extensions and AI agents:

> we don't permit the use of unauthorized third party software, including "crawlers", bots, browser plug-ins/extensions, or AI agents that copy data, modify the appearance of, or automate activity on LinkedIn's website.

The consequence, from the same page:

> Any member who uses tools for such purposes is in violation of the User Agreement. This means that they risk having their account restricted.

### Glassdoor

**Not confirmed.** The [current terms](https://www.glassdoor.com/about/terms/) refused our requests, and we did not try to get around that. The text below came from a search result for an [archived 2020 version](https://www.glassdoor.com/about/terms-2020-07-08/), not from a page we opened:

> [Search result only] Introduce software or automated agents to Glassdoor, or access Glassdoor so as to produce multiple accounts, generate automated messages, or to scrape, strip or mine data from Glassdoor without our express written permission.

The search tool reported similar wording in the current version. Someone should open the page in a normal browser and check.

### Greenhouse

[MyGreenhouse User Agreement](https://my.greenhouse.io/users/agreement), "Effective Date: January 29, 2025". It covers "your use of My Greenhouse", the optional candidate account. Users agree not to:

> use automated means, including spiders, robots, crawlers, or similar means or processes to access or use the Services.

Consequence:

> Greenhouse reserves the right to limit your use of the Services and/or to restrict, suspend or terminate your account, including if you breach this User Agreement

**Our reading:** do not automate anything on my.greenhouse.io, or use its autofill button by robot. The agreement defines its scope as the account service, not the ordinary application form. The form we opened did not link to any Greenhouse terms, only to the employer's privacy policy.

### Lever

[Terms of Service](https://www.lever.co/legal/terms-of-service), "Last updated August 25, 2023". These "govern a customer's acquisition and use" of Lever. The customer is the employer. We found nothing about applicants or bots. The form we opened linked to the *employer's* applicant terms, so those may add rules.

### Ashby

[Customer Terms](https://www.ashbyhq.com/resources/terms), "Last updated September 29, 2025". Binds employers. They ban getting around "any security or other technological features of the Service", but the promise is made by the customer. We found no applicant terms.

### Workday

[Online Terms of Service](https://www.workday.com/en-us/legal/site-terms.html), "Last Updated: 08/13/2026". Users must not:

> Develop or use any applications that interact with our Sites without our prior written consent;

> Use any data mining, robots or similar data gathering or extraction methods designed to scrape or extract data from our Sites;

**Our reading:** taken literally, the first line covers an autofill tool. But the terms apply to workday.com, pages that "directly reference these Terms", its community and its APIs. We found no link to them on the employer job site we opened. That page builds itself with scripts, so we may have missed one. Treat this as unclear.

### SmartRecruiters

[Candidate Terms of Use](https://www.smartrecruiters.com/legal/terms-of-use/), "Last modified on 14th May 2019". This one does bind applicants.

> You are responsible for maintaining the confidentiality of Your User Account credentials at all times and You shall not share them with anyone else.

It also bans use of "automatic means to access content or data from other users". That is about other people's data, not filling in your own form.

### GovernmentJobs.com (NEOGOV)

[Terms of Use](https://www.governmentjobs.com/home/termsofuse), "Effective date: December 10, 2026". Binds applicants. Users must not:

> To use any “page-scrape”, “robot”, “spider” or other automatic device, program, algorithm or methodology, or any similar process, to access, acquire, copy or monitor any portion of the Services

They also must not post "any incomplete, false, or inaccurate résumé information". The site can disable accounts.

**Our reading:** treat this site like Indeed. Open it, never automate it.

### Workable

- [Main terms](https://www.workable.com/terms), "LAST UPDATED ON NOVEMBER 24, 2026": for employers. We found no bot rule.
- [Job board terms](https://jobs.workable.com/terms), "Last update 21th September 2023": for applicants with a Workable profile. They ban putting "any form of software or scripts onto the Website", and a profile or resume "that you know or believe to be inaccurate, confidential, false or misleading".

### Others

- **ADP** ([legal terms](https://www.adp.com/legal)): bans third parties from using the login of "an ADP client or client employee, regardless of the their purported consent" to copy ADP information. It does not mention applicants.
- **BambooHR** ([terms](https://www.bamboohr.com/legal/terms-of-service), "Last updated: September 18, 2026") and **Jobvite** ([terms](https://www.jobvite.com/terms-of-use), "Last updated February 23, 2021"): both restrict copying or scraping. BambooHR's bind employers. Jobvite's cover www.jobvite.com.
- **Avature** ([terms](https://www.avature.net/terms-of-use/)): cover its company website.
- **Oracle** ([careers terms](https://www.oracle.com/careers/terms-conditions/)): "Your use of Oracle Recruiting is subject to the Oracle.com Terms of Use" when applying to Oracle itself.

### The app's existing searches

The app reads Indeed, Glassdoor and optionally LinkedIn with the python-jobspy library. On the wording above:
- Indeed says "You may not crawl, scrape, extract data from" the site without permission.
- LinkedIn bans software that scrapes its services, and its [robots.txt](https://www.linkedin.com/robots.txt) says automated access without permission "is strictly prohibited".
- Glassdoor's older terms ban scraping.
- The installed library gets Indeed results from `apis.indeed.com` with a built-in key and an iPhone browser label. That is not a public, documented route for this kind of use, as far as we know.

**Our reading:** the searches very likely conflict with these terms already. They run without logging in, so no user account is directly at stake. The likely result is blocking. Adding automated applying would raise the stakes, because it involves real accounts and real names.

The Greenhouse, Lever and Ashby sources in the code are different. They use public job feeds that those companies document.

## 5. Existing tools and what happened to them

What these tools do comes mostly from their own websites. Treat success claims with care.

| Tool | Submits by itself? | What we found |
|---|---|---|
| **Simplify Copilot** | Not by default | Fills the form, and the user clicks Submit, "unless you turn on Continue and submit automatically in Copilot settings" ([help page](https://help.simplify.jobs/en/articles/2415391-use-copilot-to-autofill-applications)) |
| **Simplify Autopilot** | Yes | Paid credits. Submits only jobs the user picks. Not all ATSs are supported ([page](https://simplify.jobs/md/ai-auto-apply)) |
| **Jobright** | Autofill tool: no | "submit each application yourself" ([page](https://jobright.ai/ai-job-apply)). It also advertises an agent that does more of the work |
| **Jobscan Auto Apply** | Only after approval | "Review and approve before every submission." ([page](https://www.jobscan.co/auto-apply)) |
| **LazyApply** | Yes | Names Greenhouse, Dice, Indeed and ZipRecruiter. Claims "your profiles will never get blocked by platforms", which it cannot promise ([page](https://lazyapply.com/)) |
| **LoopCV** | Yes, or manual | Applies daily on the user's behalf ([page](https://www.loopcv.pro/)) |
| **Sonara** | Yes | Shut down in early 2024, then bought by BOLD and relaunched, according to [a rival's review](https://careery.pro/blog/ai-job-search/sonara-ai-review). [Its site](https://www.sonara.ai/) is live |
| **AIHawk** (was Auto_Jobs_Applier) | Yes | See below |

**AIHawk's history is the closest warning for this project.** It is free, open source, and runs on the user's computer.
- In 2024 it applied through LinkedIn. LinkedIn restricted its founder's account for "repeatedly sharing content that facilitates access to tools that automate activity on LinkedIn in violation of LinkedIn’s user agreement". ([Semafor](https://www.semafor.com/article/09/12/2024/linkedins-have-nots-and-have-bots))
- LinkedIn told Business Insider in November 2024 that it "does not allow third-party software that scrapes or automates activity on LinkedIn." ([Business Insider](https://www.businessinsider.com/aihawk-applies-jobs-for-you-linkedin-risks-inaccuracies-mistakes-2024-11))
- Its current version describes applying "on the company's own form". LinkedIn is not in its list of tested sites. ([README](https://raw.githubusercontent.com/feder-cr/Jobs_Applier_AI_Agent_AIHawk/main/README.md))

Note that the founder was restricted for *sharing* the tool. That risk could reach a developer's own LinkedIn account.

**Bans and lawsuits.**
- We found no lawsuit against an auto-apply tool. LinkedIn's lawsuits have been against data scrapers.
- Many blogs say users of auto-apply tools get banned. Most sell a rival product and give no evidence. One claims a 70 to 85% ban rate. According to the search results it gives no source, so we ignored the figure.

**How employers' software reacts to mass applications:**
- **Workable** tags applications as AI-assisted and lets recruiters filter them out: "Workable detects AI-assisted applications by analyzing application metadata and identifying patterns commonly associated with automated application tools." It also uses "Rate limiting, bot management, and CAPTCHA for suspicious traffic". ([Workable](https://help.workable.com/hc/en-us/articles/35293126257815-Managing-AI-assisted-and-automated-job-applications))
- **Greenhouse** Real Talent checks phone, email, IP address and location, and "Recruiters can tag, deprioritize or block flagged applications". It says no application is rejected automatically. ([Greenhouse](https://www.greenhouse.com/blog/how-real-talent-protects-candidates-and-companies-from-fraud-in-hiring))
- **Ashby** tells employers to look for "A large number of applications from the same IP address". ([Ashby](https://docs.ashbyhq.com/what-tools-are-available-to-help-identify-fraudulent-applications-in-our-pipeline))

**Our reading:** even where nothing is banned, an application that looks automated can quietly count against the user.

## 6. Legal, privacy and honesty issues

General information about US law. Not legal advice.

### Court cases on automated access

- **Van Buren v. United States (Supreme Court, 2021).** Narrowed the main US computer-access law, the Computer Fraud and Abuse Act (CFAA). It described a "gates-up-or-down inquiry": either you may enter a system or you may not. The court left open whether contract terms alone can close the gate. ([opinion](https://www.supremecourt.gov/opinions/20pdf/19-783_k53l.pdf))
- **hiQ Labs v. LinkedIn (Ninth Circuit, 2022).** An early win for scraping public pages under the CFAA. ([opinion](https://cdn.ca9.uscourts.gov/datastore/opinions/2022/04/18/17-16783.pdf)) But hiQ then faced a ruling that it broke LinkedIn's User Agreement. The two sides then agreed to a $500,000 judgment and a permanent ban on scraping LinkedIn against its terms. ([law firm summary](https://newmedialaw.proskauer.com/2022/12/08/hiq-and-linkedin-reach-proposed-settlement-in-landmark-scraping-case/))
- **Meta v. Bright Data (N.D. California, 2024).** The court found that logged-off scraping of public pages did not break Meta's terms as written. ([order](https://storage.courtlistener.com/recap/gov.uscourts.cand.406956/gov.uscourts.cand.406956.181.0.pdf)) It turned on Meta's exact wording, so it does not settle the question for other sites.
- **LinkedIn v. ProAPIs (2025).** LinkedIn sued over scraping and fake accounts. The parties filed an agreed judgment. We read the proposed version and did not confirm the signed one. ([filing](https://storage.courtlistener.com/recap/gov.uscourts.cand.457309/gov.uscourts.cand.457309.36.0.pdf))
- **Amazon v. Perplexity (Ninth Circuit, 4 August 2026).** The most relevant case. Amazon tried to block an AI browser tool that shops for users in their own accounts. The court cancelled the order against Perplexity:

> It is the user who “accesses” Amazon’s computers, with the help of the Assistant to carry out specific acts on Amazon.com.

But a footnote keeps terms of service alive:

> This outcome does not impair Amazon’s ability to regulate access to Amazon.com via private terms of service for its users.

The court refused a rehearing on 10 September 2026. ([opinion](https://www.courthousenews.com/wp-content/uploads/2026/08/amazon-v-perplexity-ninth-circuit-opinion.pdf), [order](https://www.courthousenews.com/wp-content/uploads/2026/09/amazon-perplexity-no-rehearing.pdf))

**Our reading:** a tool that runs on the user's computer, at the user's direction, looks less like hacking under this decision. It was an early-stage ruling on specific facts, in one region of the US. It does not protect the user from an account ban, or from a claim that they broke a contract. It also makes the *user* the one who is acting, so the user carries the consequences.

### True answers

- The app must never invent or guess an answer. If it does not know, it should ask.
- AIHawk shows the danger. Its change log says that required answers missing from the resume, such as salary, start dates and relocating, are "worked out" by the AI. ([change log](https://raw.githubusercontent.com/feder-cr/Jobs_Applier_AI_Agent_AIHawk/main/CHANGELOG.md))
- For federal matters, knowingly making a "materially false, fictitious, or fraudulent statement" can be a crime. ([18 U.S.C. 1001](https://www.law.cornell.edu/uscode/text/18/1001)) Federal job applications are an example of where this could matter.

### Statements and signatures

Many forms end with "I certify this is true", a consent, or a typed signature. US law defines an electronic signature as something "executed or adopted by a person with the intent to sign the record". ([15 U.S.C. 7006](https://www.law.cornell.edu/uscode/text/15/7006)) The same law says a contract made by software can still bind a person when the software's action is "legally attributable to the person to be bound". ([15 U.S.C. 7001](https://www.law.cornell.edu/uscode/text/15/7001))

**Our reading:** the app should never tick these boxes or sign. The user should read them and do it.

### Race, gender, disability and veteran questions

- These are normally voluntary. The Greenhouse form we checked included "I don't wish to answer" for veteran status, and marked it as not required.
- The US equal employment agency says employers who need race data should collect it separately, for example with "tear-off" sheets, apart from the information used to judge the applicant. ([EEOC](https://www.eeoc.gov/pre-employment-inquiries-and-race))
- **Recent change:** a federal rule effective 21 September 2026 ended the requirement for federal contractors to ask applicants about disability, and retired the standard form, CC-305. Veteran questions are not affected. Some forms may still show the old question. ([Orrick](https://www.orrick.com/en/Insights/2026/09/OFCCP-Eliminates-Disability-Self-ID-and-Utilization-Goals-for-Federal-Contractors-Key-Takeaways))

**Our reading:** do not store these answers by default. Leave the questions blank for the user. Never guess from a name or resume.

### Work authorization

"Are you authorized to work in the US?" and "Will you need sponsorship now or in the future?" are different questions. Someone can truthfully answer yes to both. Store them separately, in the user's own words, and show both for review every time.

### Keeping resumes safe

- US consumer-protection guidance for businesses is a good rule here: "Keep only what you need for your business." ([FTC](https://www.ftc.gov/business-guidance/resources/protecting-personal-information-guide-business))
- Keep the profile on the user's computer, in a folder git ignores. The current `data/` folder already is.
- Never store Social Security numbers, dates of birth, bank details or job-site passwords.
- Other websites open in the same browser may try to contact a server on 127.0.0.1. Before the app holds a resume, check that it accepts requests only from its own page.
- Offer a "delete my profile" button.
- If an outside AI service is ever used to write answers, say clearly that the resume leaves the computer, and ask first.

## 7. Recommended plan

### Parts of the original idea that will not work

- **"Click Apply and it is sent" for every job.** No official route is open to us, and the unofficial route is unreliable and sometimes banned.
- **Applying to LinkedIn or Indeed jobs for the user.** Banned by name on Indeed and by general rules on LinkedIn. The user's account is at risk in the middle of a job search.
- **Glassdoor listings (47% of the total).** They only give a Glassdoor link, and python-jobspy does not return the employer's link for them.
- **Workday inside the app.** It refuses to be framed. Today it generally needs a separate account for each employer.
- **Sending without the user looking.** Risks false answers and signatures nobody agreed to.

### Phase 1: application kit (all 2,203 listings)

- Add a Profile page: contact details, resume files, links, common answers.
- Clicking Apply opens a panel in the app. It shows the answers with copy buttons and the resume file, and it opens the listing.
- Ask "Did you apply?" afterwards, and mark the job as Applied.
- Where the same job also appears on Indeed with an employer link, use that link instead of the Glassdoor or LinkedIn one.

Lowest risk, and useful for every job. The later phases all need this profile anyway.

### Phase 2: the real form inside the app (about 127 listings, 6%)

- For Greenhouse, Lever, Ashby, Workable and JazzHR, show the employer's form in a frame beside the saved answers.
- For Greenhouse, read the questions from the public feed first, and warn the user about any question without a saved answer.
- Always include an "Open in a new tab" button in case the frame fails.
- First step: check by hand, with a real application someone actually wants to send, that submitting from the frame works.

This is the closest safe match to "apply without leaving the app".

### Phase 3: assisted filling, user submits (about 213 listings, up to 487 with Workday)

- Open a visible browser window, fill in the known answers, attach the resume, highlight what is left, and stop.
- Start with Greenhouse, Lever and Ashby (98 listings), then add others one at a time.
- Leave blank: statements, signatures, self-identification questions, and anything without a saved answer.
- No CAPTCHA solving, no hiding that it is automated, no running in bulk. One job at a time.
- Keep a fixed block list: Indeed, LinkedIn, Glassdoor, GovernmentJobs.com and my.greenhouse.io.
- Tell users plainly that some sites may not allow it.
- Wait on Workday until its Candidate Profile is released. It may remove the need.

### Phase 4: only if people want it

- A browser extension that does the filling in the user's own browser.
- Official agent routes such as OJCP, if the large ATSs adopt them.

### Estimated coverage

These are estimates. They assume every link to a domain behaves like the one page we checked.

| Group | Sites | Listings | Share of all | Share of Indeed |
|---|---|---:|---:|---:|
| Form can be shown in the app | Greenhouse 37, Lever 33, Ashby 28, JazzHR 21, Workable 8 | 127 | 5.8% | 12.4% |
| Probably fillable in a separate window | Rippling 26, SmartRecruiters 15, BambooHR 14, Paylocity 14, ClearCompany 10, Jobvite 7 | 86 | 3.9% | 8.4% |
| Fillable after the user logs in | Workday | 274 | 12.4% | 26.8% |
| Often needs an account, or has a more complex form | Avature 47, Amazon 40, ADP 29, Oracle 27, Dayforce 26, Taleo 26, Paycom 13, GovernmentJobs.com 13 | 221 | 10.0% | 21.6% |
| Forwards somewhere else | Appcast | 15 | 0.7% | 1.5% |
| Many small sites, not checked | Other | 261 | 11.8% | 25.5% |
| Open the page only | Glassdoor 1,036, LinkedIn 145, Indeed 38 | 1,219 | 55.3% | 3.7% |

By approach:

| Approach | Listings it could cover |
|---|---|
| a. Official APIs | 0 |
| b. Robot submits | Technically up to about 487, not recommended |
| c. Assisted filling, or d. an extension | About 213, up to 487 with Workday |
| e. Form inside the app | About 127, fewer if Greenhouse links lead to employers' own sites |
| f. Email | About 3% in a small sample |
| g. Prepare and open | All 2,203 |
| h. Paid services | Similar to b |

The simplest way to raise these numbers is to find more employer links. The app already has code for reading Greenhouse, Lever and Ashby job feeds directly. Every job found that way can use phases 2 and 3, and those feeds are public and documented.

### What the profile needs to hold

**Needed for most forms**
- Legal first and last name, and preferred name
- Email and phone
- City, state, ZIP code and country. Street address only if the user wants
- Resume files (PDF and Word), with one marked as the default
- LinkedIn, portfolio, GitHub and website links

**Often asked**
- Work history: employer, title, location, dates, description
- Education: school, degree, subject, dates
- Skills, certifications, licenses and languages
- Authorized to work in the US: yes or no
- Needs sponsorship now or in the future: yes or no
- Earliest start date and notice period
- Pay expectations
- Willing to relocate, work on site or travel
- How they heard about the job
- Cover letter template
- Reusable answers to common questions, each with the date last checked

**Ask every time, and do not save by default**
- Race, gender, disability and veteran status
- Previous employment with, or relationship to, that employer
- Criminal history, non-compete agreements and security clearance
- Certifications, consents and signatures

**Never store**
- Passwords, Social Security number, date of birth, bank details

## 8. What could not be confirmed

- **Glassdoor's current terms.** The page refused our requests. The quote here is from a search result for an old version.
- **Whether sending works from inside a frame.** We only loaded the forms.
- **Workday's rules for applicants.** We found no applicant terms on the one employer site we opened. Employers may add their own.
- **Amazon.jobs terms.** The pages we tried were missing or had no readable text.
- **Applicant rules for Rippling, Dayforce, Oracle, Taleo, Paylocity, Paycom, ClearCompany, JazzHR and Appcast.** Not found, or not checked.
- **Submission APIs for Avature, Taleo, Paycom, ClearCompany, Rippling and Jobvite.** Not checked, or not settled.
- **Workday's API for submitting applications.** Described only in [Skyvern's guide](https://www.skyvern.com/blog/job-application-automation-api/). We did not open Workday's own documentation.
- **Dayforce's API for job boards.** The page did not show its text. That detail is from a search result.
- **Indeed's partner documentation.** Read through a page-reading tool that summarizes, because direct requests were blocked.
- **Individual employers' own terms.** An employer can set rules for its own form.
- **Real ban rates.** No reliable numbers found.
- **Sonara's history.** Comes from competing companies' blogs.
- **State law.** Not researched.
- **Framing and CAPTCHA results.** Based on one page per site, on one day.

## 9. Sources

All checked on 2026-12-26. Some sites, such as ADP and Indeed, sometimes refuse automated requests, so a link checker may report errors that a normal browser will not see.

**Terms and policies**
- [Indeed terms](https://www.indeed.com/legal) and [job seeker guidelines](https://in.indeed.com/help/job-seekers/articles/360028540531-indeed-jobseeker-guidelines?hl=en&co=IN)
- LinkedIn: [User Agreement](https://www.linkedin.com/legal/user-agreement), [prohibited software](https://www.linkedin.com/help/linkedin/answer/a1341387), [automated activity](https://www.linkedin.com/help/linkedin/answer/a1340567/), [robots.txt](https://www.linkedin.com/robots.txt)
- Glassdoor: [current terms](https://www.glassdoor.com/about/terms/) (blocked), [2020 terms](https://www.glassdoor.com/about/terms-2020-07-08/) (search result only)
- [MyGreenhouse User Agreement](https://my.greenhouse.io/users/agreement) and [FAQ](https://support.greenhouse.io/hc/en-us/articles/43418495049499-MyGreenhouse-FAQ-for-Candidates)
- [Lever](https://www.lever.co/legal/terms-of-service), [Ashby](https://www.ashbyhq.com/resources/terms), [Workday](https://www.workday.com/en-us/legal/site-terms.html), [SmartRecruiters](https://www.smartrecruiters.com/legal/terms-of-use/), [GovernmentJobs.com](https://www.governmentjobs.com/home/termsofuse)
- [Workable](https://www.workable.com/terms) and [Workable job board](https://jobs.workable.com/terms)
- [ADP](https://www.adp.com/legal), [BambooHR](https://www.bamboohr.com/legal/terms-of-service), [Jobvite](https://www.jobvite.com/terms-of-use), [Avature](https://www.avature.net/terms-of-use/), [Oracle careers](https://www.oracle.com/careers/terms-conditions/)

**Developer documentation**
- [Greenhouse Job Board API](https://docs.greenhouse.io/job-board.html), [Candidate Ingestion API](https://docs.greenhouse.io/candidate-ingestion.html), [partner program](https://www.greenhouse.com/integration-partner)
- [Lever Postings API](https://raw.githubusercontent.com/lever/postings-api/master/README.md)
- Ashby: [submit](https://developers.ashbyhq.com/reference/applicationformsubmit), [public job feed](https://developers.ashbyhq.com/docs/public-job-posting-api), [custom careers page](https://developers.ashbyhq.com/docs/creating-a-custom-careers-page)
- SmartRecruiters: [Application API](https://developers.smartrecruiters.com/docs/application-api), [API platform](https://developers.smartrecruiters.com/docs/the-smartrecruiters-platform)
- [Workable](https://workable.readme.io/reference/job-candidates-create), [BambooHR](https://documentation.bamboohr.com/reference/create-candidate), [JazzHR](https://www.resumatorapi.com/v1/), [Oracle](https://docs.oracle.com/en/cloud/saas/human-resources/farws/op-recruitingcejobapplications-post.html), [ADP](https://marketplace-cdn.adp.com/dev-portal/pdf/protected/Job_Applications_V2_API_Guide_for_ADP_Recruiting_Management)
- [Dayforce](https://help.dayforce.com/r/documents/Dayforce-RESTful-Web-Services-Developer-Guide/RESTful-POST-Candidate-Sourcing) (search result only)
- [LinkedIn Apply Connect](https://learn.microsoft.com/en-us/linkedin/talent/apply-connect/apply-connect-overview?view=li-lts-2026-11), [Indeed Apply](https://docs.indeed.com/indeed-apply/)
- [Chrome Web Store registration](https://developer.chrome.com/docs/webstore/register), [X-Frame-Options (MDN)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options)

**Company news and employer tools**
- [Workday Candidate Profile](https://newsroom.workday.com/2026-10-13-New-Workday-Candidate-Profile-Lets-Job-Seekers-Save-Their-Information-Once-and-Use-It-Every-Time-They-Apply-Through-Workday)
- [Workable on automated applications](https://help.workable.com/hc/en-us/articles/35293126257815-Managing-AI-assisted-and-automated-job-applications), [Greenhouse Real Talent](https://www.greenhouse.com/blog/how-real-talent-protects-candidates-and-companies-from-fraud-in-hiring), [Ashby on fraudulent applications](https://docs.ashbyhq.com/what-tools-are-available-to-help-identify-fraudulent-applications-in-our-pipeline)
- [OJCP article](https://aaif.io/blog/agents-are-applying-for-jobs-building-an-open-protocol-for-hiring)

**Tools (vendor pages, reviews and press)**
- Simplify: [Copilot](https://help.simplify.jobs/en/articles/2415391-use-copilot-to-autofill-applications), [Autopilot](https://simplify.jobs/md/ai-auto-apply)
- AIHawk: [README](https://raw.githubusercontent.com/feder-cr/Jobs_Applier_AI_Agent_AIHawk/main/README.md), [site notes](https://raw.githubusercontent.com/feder-cr/Jobs_Applier_AI_Agent_AIHawk/main/docs/sites.md), [change log](https://raw.githubusercontent.com/feder-cr/Jobs_Applier_AI_Agent_AIHawk/main/CHANGELOG.md)
- [LazyApply](https://lazyapply.com/), [LoopCV](https://www.loopcv.pro/), [LoopCV developers](https://www.loopcv.pro/developers/), [Jobright](https://jobright.ai/ai-job-apply), [Jobscan](https://www.jobscan.co/auto-apply), [Sonara](https://www.sonara.ai/), [Sonara review by a rival](https://careery.pro/blog/ai-job-search/sonara-ai-review)
- Skyvern: [guide](https://www.skyvern.com/blog/job-application-automation-api/), [pricing](https://www.skyvern.com/pricing)
- Press: [Semafor](https://www.semafor.com/article/09/12/2024/linkedins-have-nots-and-have-bots), [Business Insider](https://www.businessinsider.com/aihawk-applies-jobs-for-you-linkedin-risks-inaccuracies-mistakes-2024-11)

**Law**
- [Van Buren](https://www.supremecourt.gov/opinions/20pdf/19-783_k53l.pdf), [hiQ v. LinkedIn](https://cdn.ca9.uscourts.gov/datastore/opinions/2022/04/18/17-16783.pdf), [hiQ settlement summary](https://newmedialaw.proskauer.com/2022/12/08/hiq-and-linkedin-reach-proposed-settlement-in-landmark-scraping-case/), [Meta v. Bright Data](https://storage.courtlistener.com/recap/gov.uscourts.cand.406956/gov.uscourts.cand.406956.181.0.pdf), [LinkedIn v. ProAPIs](https://storage.courtlistener.com/recap/gov.uscourts.cand.457309/gov.uscourts.cand.457309.36.0.pdf)
- Amazon v. Perplexity: [opinion](https://www.courthousenews.com/wp-content/uploads/2026/08/amazon-v-perplexity-ninth-circuit-opinion.pdf), [rehearing denied](https://www.courthousenews.com/wp-content/uploads/2026/09/amazon-perplexity-no-rehearing.pdf)
- [18 U.S.C. 1001](https://www.law.cornell.edu/uscode/text/18/1001), [15 U.S.C. 7001](https://www.law.cornell.edu/uscode/text/15/7001), [15 U.S.C. 7006](https://www.law.cornell.edu/uscode/text/15/7006)
- [EEOC on race inquiries](https://www.eeoc.gov/pre-employment-inquiries-and-race), [Orrick on the disability form rule](https://www.orrick.com/en/Insights/2026/09/OFCCP-Eliminates-Disability-Self-ID-and-Utilization-Goals-for-Federal-Contractors-Key-Takeaways), [FTC data guide](https://www.ftc.gov/business-guidance/resources/protecting-personal-information-guide-business)
