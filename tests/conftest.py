import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from jobhunter.config import load_config  # noqa: E402
from jobhunter.models import Job  # noqa: E402


@pytest.fixture(scope="session")
def cfg():
    """The real config.yaml: these tests double as a check on your keyword setup."""
    return load_config(ROOT / "config.yaml")


def make_job(title="Data Analyst", company="Acme", location="Chicago, IL", **kw) -> Job:
    base = dict(
        title=title, company=company, location=location, is_remote=False,
        date_posted=date.today(), source="Indeed",
        job_url=kw.pop("job_url", f"https://www.indeed.com/viewjob?jk={abs(hash((title, company, location)))}"),
        apply_url=kw.pop("apply_url", None) or "",
    )
    base.update(kw)
    job = Job(**base)
    if not job.apply_url:
        job.apply_url = job.job_url
    return job
