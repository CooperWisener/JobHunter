import pytest

from jobhunter.sources.ats_src import _place, us_remote


@pytest.mark.parametrize("text,expected", [
    ("Chicago, IL", ("Chicago, IL", False)),
    ("Oak Brook, IL", ("Chicago, IL", False)),
    ("St. Paul, MN", ("Minneapolis, MN", False)),
    ("Remote, United States", ("Remote", True)),
    ("Remote", ("Remote", True)),
    ("Remote, Canada", None),
    ("London, UK", None),
    ("New York, NY", None),
    ("Remote, Canada; Remote, United States", ("Remote", True)),
])
def test_place(cfg, text, expected):
    assert _place(text, False, cfg.defaults) == expected


def test_us_remote():
    assert us_remote("Remote - US")
    assert not us_remote("Remote - EMEA")
    assert not us_remote("Austin, TX")
