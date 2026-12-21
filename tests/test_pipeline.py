from lead_agent import config
from lead_agent.pipeline import _cap_pages, _clean_domain, decide_status
from lead_agent.schemas import DomainResult, Person


def full_result(**overrides) -> DomainResult:
    data = dict(
        domain="acme.com",
        status="failed",
        company_overview="Acme builds tools. It was founded in 2020.",
        target_audience="Developers",
        contact_emails=["contact@acme.com"],
        leadership=[Person(name="Jane Doe", title="CEO")],
    )
    data.update(overrides)
    return DomainResult(**data)


def test_status_ok_when_all_fields_and_no_failed_pages():
    assert decide_status(full_result()) == "ok"


def test_status_partial_when_any_page_failed():
    assert decide_status(full_result(pages_failed=["https://acme.com/team: 404"])) == "partial"


def test_status_partial_when_field_missing():
    assert decide_status(full_result(leadership=[])) == "partial"
    assert decide_status(full_result(contact_emails=[])) == "partial"


def test_cap_pages_respects_page_and_total_caps():
    pages = [("https://acme.com", "a" * 50_000)] * 6
    capped = _cap_pages(pages)
    assert all(len(text) <= config.PAGE_CHAR_CAP for _, text in capped)
    assert sum(len(text) for _, text in capped) <= config.TOTAL_CHAR_CAP
    assert len(capped) == 5


def test_clean_domain_strips_scheme_and_slashes():
    assert _clean_domain("https://www.Example.com/") == "www.example.com"
    assert _clean_domain("acme.com") == "acme.com"
