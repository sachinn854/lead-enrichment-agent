from lead_agent.fetcher import is_blocked


def page(text: str, title: str = "Acme Tools") -> str:
    return f"<html><head><title>{title}</title></head><body><p>{text}</p></body></html>"


def test_normal_page_not_blocked():
    assert is_blocked(200, page("Acme builds developer tools. " * 20)) is False


def test_tiny_text_blocked():
    assert is_blocked(200, "<html><body><p>Hello</p></body></html>") is True


def test_block_status_with_short_text_blocked():
    assert is_blocked(403, page("Forbidden page here. " * 30)) is True


def test_block_status_with_long_text_not_blocked():
    assert is_blocked(403, page("Some useful content about Acme. " * 80)) is False


def test_block_marker_in_title_blocked():
    assert is_blocked(200, page("Acme builds developer tools. " * 20, title="Just a moment...")) is True


def test_block_marker_in_text_blocked():
    assert is_blocked(200, page("Please verify you are human before continuing. " * 20)) is True
