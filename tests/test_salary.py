import pytest

from jobhunter.salary import annual_range, salary_text


def test_yearly_high_paired_with_a_shorter_interval():
    """Real listing: "$7,423 - $10,093 per month ($89,076 - $121,116 per year)"."""
    assert annual_range(7423, 121116, "monthly") == (89076, 121116)
    assert annual_range(20, 52000, "hourly") == (41600, 52000)


def test_normal_ranges_are_unchanged():
    assert annual_range(7423, 10093, "monthly") == (89076, 121116)
    assert annual_range(20, 90, "hourly") == (41600, 187200)
    assert annual_range(50000, 700000, "yearly") == (50000, 700000)


@pytest.mark.parametrize("args,expected", [
    ((70000, 85000, "yearly"), "$70,000–$85,000"),
    ((25.79, 25.79, "hourly"), "$53,643"),
    ((5193, 7968, "monthly"), "$62,316–$95,616"),
    ((60000, None, "yearly"), "$60,000"),
    ((None, None, None), ""),
    ((60000, 80000, "yearly", "USD", "estimated"), "$60,000–$80,000 (est.)"),
])
def test_salary_text(args, expected):
    assert salary_text(*args) == expected
