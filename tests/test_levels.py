"""Wording here is taken from real postings."""
import pytest

from conftest import make_job
from jobhunter.dedupe import SeenStore
from jobhunter.experience import years_needed
from jobhunter.filters import drop_reason
from jobhunter.levels import classify
from jobhunter.pipeline import process
from jobhunter.runlog import RunStats


@pytest.mark.parametrize("text,low,shown", [
    ("* 3+ years of experience in data analysis", 3, "3+ years"),
    ("* 3\\+ years of experience in data analysis", 3, "3+ years"),
    ("* Requires five (5) years of professional experience", 5, "5 years"),
    ("* Three or more years of experience in data analytics", 3, "3+ years"),
    ("* Three (3) plus years of experience in data analysis", 3, "3+ years"),
    ("* ONE (1)+ year of overall work experience", 1, "1+ years"),
    ("* Five to eight (5-8) years of health care operations experience", 5, "5-8 years"),
    ("* 0-2+ years of experience in software design", 0, "0-2 years"),
    ("* 3 - 5 years in IS/IT", 3, "3-5 years"),
    ("* 3+ years as a Business Analyst", 3, "3+ years"),
    ("* Masters degree + 12 months experience.", 1, "12 months"),
    ("No prior experience required, we train you", 0, "None required"),
    # Highest required figure decides
    ("* 5+ years of experience in analysis\n* 2+ years of experience with SQL", 5, "5+ years"),
    # Preferred years don't count when others are required
    ("**Required**\n* 1+ years of experience in SQL\n**Preferred**\n* 5+ years of experience in Tableau", 1, "1+ years"),
    ("* 2-3 Years' Experience in accounting roles preferred", 2, "2-3 years (preferred)"),
    ("* 2–4 years of hands-on admin experience in a live org, ideally B2B SaaS.", 2, "2-4 years"),
    # Degree alternatives
    ("* Minimum of 10+ years’ experience as a database analyst and a BA/BS Or in lieu: BA/BS with 15 years’ experience",
     10, "10+ years"),
    ("* Bachelor's Degree and 4-8+ years of experience or 8-12 years of experience in lieu of degree", 4, "4-8 years"),
    ("Four years of experience in data mining.\na bachelor's degree may substitute for four years of general experience",
     0, "None required with a bachelor's"),
    ("a combination of education and experience totaling a minimum of **six (6) years** of experience",
     2, "2 years with a bachelor's"),
])
def test_years_needed(text, low, shown):
    y = years_needed(text)
    assert (y.low, str(y)) == (low, shown)


@pytest.mark.parametrize("text", [
    "", None, "Our team has over 15 years of experience in healthcare.",
    "Fully vested after 3 years", "completion of four (4) years of college with coursework in statistics",
    "* 21 days of paid time off in the first year", "Celebrating 75 years in business",
])
def test_not_a_requirement(text):
    assert years_needed(text) is None


@pytest.mark.parametrize("title,desc,kw,expected", [
    ("Junior Data Analyst", "", {}, "Entry"),
    ("Entry Level Salesforce Administrator", "3+ years of experience", {}, "Entry"),
    ("CRM Administrator Apprentice", "", {}, "Entry"),
    ("Staff Business Systems Analyst", "", {}, "Senior"),
    ("Data Analyst", "2+ years of experience", {}, "Entry"),
    ("Data Analyst", "3+ years of experience", {}, "Mid"),
    ("Data Analyst", "8 years of experience", {}, "Senior"),
    ("Business Analyst I", "4+ years of experience", {}, "Mid"),       # years beat the numeral
    ("Data Analyst I SQL", "", {}, "Entry"),
    ("Business Analyst II/III", "", {}, "Mid"),
    ("Data Analyst IV, Healthcare Quality", "", {}, "Senior"),
    ("Data Analyst", "This is an entry-level position on our team.", {}, "Entry"),
    ("Data Analyst", "You will mentor entry-level analysts.", {}, "Unclear"),
    ("Data Analyst", "As a mid-level Business Analyst, you'll help", {}, "Mid"),
    ("Data Analyst", "", {"job_level": "entry level"}, "Entry"),
    ("Data Analyst", "", {"job_level": "mid-senior level"}, "Mid"),
    ("Data Analyst", "", {"job_level": "not applicable"}, "Unclear"),
    ("Data Analyst", "High school diploma. Follow established procedures.", {}, "Likely entry"),
    ("Data Analyst", "Proven track record. Deep understanding of SAP.", {}, "Likely experienced"),
    ("Data Analyst", "Use SQL.", {"min_amount": 144000, "interval": "yearly"}, "Likely experienced"),
    ("Data Analyst", "Use SQL.", {}, "Unclear"),
])
def test_level(cfg, title, desc, kw, expected):
    level, why, _ = classify(make_job(title, description=desc, **kw), cfg.defaults)
    assert level == expected, why
    assert why


def test_level_filter(cfg):
    assert drop_reason(make_job(level="Mid"), cfg.defaults)
    for keep in ("Entry", "Likely entry", "Unclear"):
        assert drop_reason(make_job(level=keep), cfg.defaults) is None


def test_copy_without_description_borrows_level(cfg, tmp_path):
    """The LinkedIn copy has no description; it must not slip through as Unclear."""
    jobs = [make_job(source="Indeed", job_url="https://a.com/1", description="5+ years of experience"),
            make_job(source="LinkedIn", job_url="https://b.com/2")]
    store = SeenStore(tmp_path / "s.db")
    assert process(jobs, cfg, cfg.categories, RunStats(), store) == []
    store.close()


def test_date_collected_and_lookback(cfg, tmp_path):
    from datetime import date, timedelta
    old = make_job(date_posted=date.today() - timedelta(days=30))
    store = SeenStore(tmp_path / "s.db")
    assert process([old], cfg, cfg.categories, RunStats(), store) == []
    wide = cfg.model_copy(update={"lookback_days": 40})
    [job] = process([old], wide, wide.categories, RunStats(), store)
    store.close()
    assert job.to_row()["date_collected"] == date.today()
    assert job.to_row()["date_posted"] == old.date_posted


def test_onsite_job_from_remote_search_is_dropped(cfg):
    onsite = dict(search_location="Remote", is_remote=False)
    assert drop_reason(make_job(location="Houston, TX", **onsite), cfg.defaults)
    assert drop_reason(make_job(location="Denver, CO", **onsite), cfg.defaults) is None
    assert drop_reason(make_job(location="Remote", search_location="Remote", is_remote=True), cfg.defaults) is None


def test_same_posting_under_two_company_names():
    from jobhunter.dedupe import dedupe_run
    text = "Build reports for the supply team. " * 30
    a = make_job(company="Amazon.com", description=text)
    b = make_job(company="Amazon Data Services, Inc.", description=text, source="Glassdoor")
    other_city = make_job(company="Amazon.com", location="Denver, CO", description=text)
    kept, dupes = dedupe_run([a, b, other_city])
    assert (len(kept), dupes) == (2, 1)


@pytest.mark.parametrize("title,searched,expected", [
    ("RN Case Manager", "Registered Nurse", "Entry"), ("Project Manager", "Project Manager", "Entry"),
    ("Senior Project Manager", "Project Manager", "Senior"), ("Restaurant Manager", "Restaurant Manager", "Entry"),
    ("Restaurant Manager", "Cook", "Senior"), ("Solutions Architect", "Solutions Architect", "Entry"),
    ("Staff Accountant", "Accountant", "Entry"), ("Senior Data Analyst", "Senior Data Analyst", "Senior"),
])
def test_role_names_are_not_seniority(cfg, title, searched, expected):
    s = cfg.defaults.model_copy(update={"searched_title": searched})
    assert classify(make_job(title, description="1+ years of experience"), s)[0] == expected
