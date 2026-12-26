from datetime import date, timedelta

import pytest

from conftest import make_job
from jobhunter.config import Settings
from jobhunter.filters import drop_reason, title_excludes

SENIOR_WORDS = Settings(exclude_title_keywords=["senior", "sr", "lead", "head", "vice president", "intern", "manager"])


@pytest.mark.parametrize("title", ["Senior Data Analyst", "Sr. Data Analyst", "Lead Business Analyst", "Data Analyst Intern",
                                   "Head of BI", "Associate Vice President, Data", "Data Analytics Manager"])
def test_excluded_words(title):
    assert title_excludes(make_job(title), SENIOR_WORDS)


@pytest.mark.parametrize("title", ["Leadership Development Analyst", "Data Analyst - Internal Audit",
                                   "Headcount Planning Analyst", "Business Analyst"])
def test_exclude_is_whole_word_only(title):
    assert title_excludes(make_job(title), SENIOR_WORDS) is None


def test_job_type():
    s = Settings(job_type="fulltime")
    assert drop_reason(make_job(job_type="contract"), s)
    for keep in ("fulltime", "other", None):     # "other" is LinkedIn's "unspecified"
        assert drop_reason(make_job(job_type=keep), s) is None


def test_posting_date():
    old = make_job(date_posted=date.today() - timedelta(days=20))
    assert drop_reason(old, Settings(posted_within_days=14))
    assert drop_reason(old, Settings(posted_within_days=30)) is None
    assert drop_reason(make_job(date_posted=None), Settings()) is None
