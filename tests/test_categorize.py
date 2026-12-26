import pytest

from conftest import make_job
from jobhunter.categorize import categorize
from jobhunter.filters import drop_reason, title_excludes


def cat_of(cfg, title, search_category="", description=""):
    job = make_job(title, search_category=search_category, description=description)
    return categorize(job, cfg.categories, cfg.defaults.min_category_score).category


@pytest.mark.parametrize("title,expected", [
    # Umbrella examples from the brief
    ("Salesforce Consultant", "Salesforce Consultant"),
    ("Salesforce Functional Consultant", "Salesforce Consultant"),
    ("Salesforce Business Analyst", "Salesforce Consultant"),
    ("CRM Consultant (Salesforce)", "Salesforce Consultant"),
    ("Salesforce Analyst", "Salesforce Consultant"),
    # Admin
    ("Salesforce Administrator", "Salesforce Admin"),
    ("Salesforce Admin", "Salesforce Admin"),
    ("Salesforce.com Administrator II", "Salesforce Admin"),
    # Data Analyst
    ("Data Analyst", "Data Analyst"),
    ("Data Analyst II", "Data Analyst"),
    ("Business Intelligence Analyst", "Data Analyst"),
    ("BI Analyst", "Data Analyst"),
    ("Reporting Analyst", "Data Analyst"),
    ("Marketing Analytics Analyst", "Data Analyst"),
    # Business Analyst
    ("Business Analyst", "Business Analyst"),
    ("IT Business Analyst", "Business Analyst"),
    ("Business Systems Analyst", "Business Analyst"),
    ("Business Process Analyst", "Business Analyst"),
    # No category
    ("Geospatial Manager", None),
    ("Salesforce Developer", None),
    ("Salesforce Solution Architect", None),
    ("Data Engineer", None),
    ("Branch Marketing Strategist", None),
    ("Systems Administrator", None),
    ("Data Entry Clerk", None),
])
def test_umbrella_matching(cfg, title, expected):
    assert cat_of(cfg, title) == expected


def test_each_job_gets_exactly_one_category(cfg):
    # "Business Data Analyst" scores in both analyst categories; best one wins.
    assert cat_of(cfg, "Business Data Analyst") == "Data Analyst"


def test_tie_goes_to_searching_category(cfg):
    from jobhunter.config import Category
    a = Category(tab="A", search_terms=["x"], include_keywords={"analyst": 4})
    b = Category(tab="B", search_terms=["x"], include_keywords={"analyst": 4})
    job = make_job("Analyst", search_category="B")
    assert categorize(job, [a, b], 4).category == "B"
    job = make_job("Analyst", search_category="")
    assert categorize(job, [a, b], 4).category == "A"   # falls back to config order


def test_description_only_breaks_ties_never_qualifies(cfg):
    # Title alone must reach the threshold; description can't carry it.
    assert cat_of(cfg, "Analyst", description="salesforce salesforce crm consultant") is None


@pytest.mark.parametrize("title", [
    "Senior Data Analyst", "Sr. Data Analyst", "Sr Business Analyst", "Lead Business Analyst",
    "Salesforce Consulting Senior Associate", "Director, Data Analytics", "Data Analyst Intern",
    "Principal Business Analyst", "Head of BI", "Associate Vice President, Data", "Data Analytics Manager",
])
def test_seniority_titles_excluded(cfg, title):
    assert title_excludes(make_job(title), cfg.defaults) is not None


@pytest.mark.parametrize("title", ["Leadership Development Analyst", "Data Analyst - Internal Audit",
                                   "Headcount Planning Analyst", "Business Analyst"])
def test_exclude_is_whole_word_only(cfg, title):
    assert title_excludes(make_job(title), cfg.defaults) is None


def test_job_type_filter(cfg):
    s = cfg.defaults  # fulltime
    assert drop_reason(make_job(job_type="contract"), s)
    assert drop_reason(make_job(job_type="fulltime"), s) is None
    assert drop_reason(make_job(job_type="other"), s) is None   # LinkedIn's "unspecified"
    assert drop_reason(make_job(job_type=None), s) is None


def test_max_years_filter(cfg):
    s = cfg.defaults.model_copy(update={"max_years_experience": 3})
    assert drop_reason(make_job(description="Requires 5+ years of experience."), s)
    assert drop_reason(make_job(description="2-4 years of experience in SQL."), s) is None
    assert drop_reason(make_job(description="No years mentioned."), s) is None  # kept
