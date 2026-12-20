from lead_agent.grounding import blend_confidence, completeness, ground
from lead_agent.schemas import CompanyIntel, Hints, Person

HINTS = Hints(
    emails={"contact@acme.com", "jane@acme.com"},
    linkedin_urls={"https://www.linkedin.com/in/janedoe"},
)
PAGE_TEXTS = ["Jane Doe is the CEO of Acme. Contact us at contact@acme.com."]


def make_intel(**overrides) -> CompanyIntel:
    data = dict(
        company_overview="Acme builds widgets for teams. It was founded in 2020.",
        target_audience="Operations teams",
        contact_emails=["contact@acme.com", "fake@acme.com"],
        leadership=[
            Person(name="Jane Doe", title="CEO", linkedin_url="https://linkedin.com/in/fake-profile"),
            Person(name="Ghost Person", title="CTO", linkedin_url=None),
        ],
        data_confidence_score=0.8,
    )
    data.update(overrides)
    return CompanyIntel(**data)


def test_invented_email_dropped_real_kept():
    grounded = ground(make_intel(), HINTS, PAGE_TEXTS)
    assert grounded.contact_emails == ["contact@acme.com"]
    assert "fake@acme.com" not in grounded.contact_emails


def test_invented_person_dropped_real_kept():
    grounded = ground(make_intel(), HINTS, PAGE_TEXTS)
    names = [p.name for p in grounded.leadership]
    assert names == ["Jane Doe"]


def test_invented_linkedin_set_to_null_real_kept():
    grounded = ground(make_intel(), HINTS, PAGE_TEXTS)
    assert grounded.leadership[0].linkedin_url is None

    intel = make_intel(
        leadership=[Person(name="Jane Doe", title="CEO", linkedin_url="https://www.linkedin.com/in/janedoe/?x=1")]
    )
    grounded = ground(intel, HINTS, PAGE_TEXTS)
    assert grounded.leadership[0].linkedin_url == "https://linkedin.com/in/janedoe"

    intel_no_hint = make_intel(
        leadership=[Person(name="Jane Doe", title="CEO", linkedin_url="https://linkedin.com/in/janedoe")]
    )
    grounded = ground(intel_no_hint, Hints(emails=set(), linkedin_urls=set()), PAGE_TEXTS)
    assert grounded.leadership[0].linkedin_url is None


def test_confidence_always_between_zero_and_one():
    grounded = ground(make_intel(), HINTS, PAGE_TEXTS)
    for llm_score in (0.0, 0.5, 1.0, 1.5, -1.0):
        for pages_ok, pages_total in ((0, 0), (1, 5), (3, 3), (5, 3)):
            score = blend_confidence(llm_score, grounded, pages_ok, pages_total)
            assert 0.0 <= score <= 1.0


def test_completeness_formula():
    grounded = ground(make_intel(), HINTS, PAGE_TEXTS)
    assert rounded(completeness(grounded, 3, 3)) == 0.9
    assert rounded(completeness(grounded, 1, 5)) == 0.6


def rounded(value: float) -> float:
    return round(value, 4)
