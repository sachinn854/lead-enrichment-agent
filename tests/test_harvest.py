from lead_agent.harvest import harvest, normalize_linkedin


def test_harvest_emails_and_linkedin():
    html = """
    <a href="mailto:Hello@Acme.com?subject=hi">Mail</a>
    <a href="mailto:sales@acme.com">Sales</a>
    <a href="https://www.linkedin.com/in/jane-doe/?trk=x">Jane</a>
    <a href="https://linkedin.com/company/acme/">Acme</a>
    <a href="https://twitter.com/acme">Twitter</a>
    <p>Reach us at support@acme.com. Assets: logo@2x.png, test@example.com</p>
    """
    hints = harvest(html)
    assert {"hello@acme.com", "sales@acme.com", "support@acme.com"} <= hints.emails
    assert "test@example.com" not in hints.emails
    assert not any(email.endswith(".png") for email in hints.emails)
    assert hints.linkedin_urls == {
        "https://linkedin.com/in/jane-doe",
        "https://linkedin.com/company/acme",
    }


def test_harvest_empty_html():
    hints = harvest("")
    assert hints.emails == set()
    assert hints.linkedin_urls == set()


def test_normalize_linkedin_rules():
    assert normalize_linkedin("https://www.linkedin.com/in/Jane-Doe/?x=1") == "https://linkedin.com/in/jane-doe"
    assert normalize_linkedin("https://linkedin.com/company/acme/") == "https://linkedin.com/company/acme"
    assert normalize_linkedin("https://example.com/in/jane-doe") is None
    assert normalize_linkedin("https://linkedin.com/feed") is None
