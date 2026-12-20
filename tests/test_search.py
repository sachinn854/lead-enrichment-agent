from lead_agent.search import pick_linkedin


RESULTS = [
    {"url": "https://www.linkedin.com/company/acme", "title": "Acme | LinkedIn"},
    {"url": "https://www.linkedin.com/in/janedoe?trk=abc", "title": "Jane Doe - CEO - Acme | LinkedIn"},
    {"url": "https://www.linkedin.com/in/someoneelse", "title": "Someone Else - Acme | LinkedIn"},
    {"url": "https://example.com/in/janedoe", "title": "Jane Doe | LinkedIn"},
]


def test_accepts_linkedin_profile_with_matching_name():
    assert pick_linkedin(RESULTS, "Jane Doe") == "https://linkedin.com/in/janedoe"


def test_rejects_wrong_name_company_page_and_non_linkedin():
    assert pick_linkedin(RESULTS, "John Smith") is None
    assert pick_linkedin(RESULTS[:1], "Jane Doe") is None
    assert pick_linkedin(RESULTS[3:], "Jane Doe") is None
