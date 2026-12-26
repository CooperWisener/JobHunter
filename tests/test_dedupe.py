from conftest import make_job
from jobhunter.dedupe import SeenStore, dedupe_run, fuzzy_key, norm_company, norm_title, url_key


def test_url_key_strips_tracking():
    a = "https://www.indeed.com/viewjob?jk=abc123&from=serp&tk=xyz"
    b = "https://indeed.com/viewjob?tk=other&jk=abc123"
    assert url_key(a) == url_key(b) == "indeed.com/viewjob?jk=abc123"


def test_url_key_linkedin_variants():
    a = "https://www.linkedin.com/jobs/view/4496741221/?refId=foo&trackingId=bar"
    b = "https://linkedin.com/jobs/view/salesforce-consultant-at-acme-4496741221"
    assert url_key(a) == url_key(b) == "linkedin.com/jobs/view/4496741221"


def test_url_key_different_jobs_differ():
    assert url_key("https://indeed.com/viewjob?jk=1") != url_key("https://indeed.com/viewjob?jk=2")


def test_company_and_title_normalization():
    assert norm_company("Acme, Inc.") == norm_company("ACME") == norm_company("The Acme Company")
    assert norm_title("Sr. Data Analyst") == norm_title("Senior Data Analyst")
    assert norm_title("Data Analyst (Remote)") == norm_title("Data Analyst")


def test_same_job_on_two_sites_keeps_best_copy():
    indeed = make_job("Salesforce Consultant", "Acme, Inc.", job_url="https://indeed.com/viewjob?jk=1",
                      apply_url="https://acme.com/careers/42", min_amount=80000, max_amount=95000)
    linkedin = make_job("Salesforce Consultant", "ACME", job_url="https://linkedin.com/jobs/view/99999999",
                        source="LinkedIn", description="long description")
    kept, removed = dedupe_run([linkedin, indeed])
    assert removed == 1 and len(kept) == 1
    assert kept[0].source == "Indeed"         # has salary + direct link
    assert kept[0].job_id


def test_same_url_seen_twice_in_run():
    a = make_job(job_url="https://indeed.com/viewjob?jk=7&from=a")
    b = make_job(job_url="https://indeed.com/viewjob?jk=7&from=b", location="Chicago, IL")
    assert len(dedupe_run([a, b])[0]) == 1


def test_different_locations_are_different_jobs():
    a = make_job("Data Analyst", "Acme", "Chicago, IL", job_url="https://x.com/1")
    b = make_job("Data Analyst", "Acme", "Denver, CO", job_url="https://x.com/2")
    assert fuzzy_key(a) != fuzzy_key(b)
    assert len(dedupe_run([a, b])[0]) == 2


def test_seen_store_across_runs(tmp_path):
    db = tmp_path / "state.db"
    store = SeenStore(db)
    assert store.is_empty()
    run1 = dedupe_run([make_job("Data Analyst", "Acme", job_url="https://indeed.com/viewjob?jk=1")])[0]
    new, seen = store.filter_new(run1)
    assert (len(new), seen) == (1, 0)
    store.mark(new)
    store.close()

    store = SeenStore(db)  # next day
    assert not store.is_empty()
    again_other_site = make_job("Data Analyst", "ACME Inc", job_url="https://linkedin.com/jobs/view/12345678")
    brand_new = make_job("Business Analyst", "Acme", job_url="https://indeed.com/viewjob?jk=2")
    new, seen = store.filter_new(dedupe_run([again_other_site, brand_new])[0])
    assert [j.title for j in new] == ["Business Analyst"] and seen == 1
    store.close()
