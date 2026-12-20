from lead_agent.discovery import discover, fallback_urls


SAMPLE_HTML = """
<html><body>
  <a href="/about">About us</a>
  <a href="/team">Our team</a>
  <a href="/blog/post-1">Blog post</a>
  <a href="/docs/getting-started">Docs</a>
  <a href="https://twitter.com/acme">Twitter</a>
  <a href="https://other-domain.com/about">External about</a>
  <a href="/pricing">Pricing</a>
  <a href="#top">Back to top</a>
  <a href="/brochure.pdf">Brochure</a>
</body></html>
"""


def test_about_and_team_outrank_blog_and_external_excluded():
    urls = discover(SAMPLE_HTML, "https://acme.com")
    assert "https://acme.com/about" in urls
    assert "https://acme.com/team" in urls
    assert urls.index("https://acme.com/about") < 2
    assert urls.index("https://acme.com/team") < 2
    assert not any("blog" in u for u in urls)
    assert not any("other-domain" in u or "twitter" in u for u in urls)
    assert not any("brochure" in u for u in urls)


def test_fallback_used_when_fewer_than_two_found():
    html = '<html><body><a href="/">Home</a><a href="https://x.com/about">x</a></body></html>'
    urls = discover(html, "https://acme.com")
    assert urls == fallback_urls("https://acme.com")[:4]


def test_max_four_subpages():
    html = '<a href="/about">a</a><a href="/team">t</a><a href="/contact">c</a><a href="/pricing">p</a><a href="/company">co</a>'
    urls = discover(html, "https://acme.com")
    assert len(urls) == 4
