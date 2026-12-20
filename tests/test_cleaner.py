from lead_agent.cleaner import clean


RAW_HTML = """
<html>
<head>
  <title>Acme Cloud</title>
  <meta name="description" content="Acme Cloud builds developer tools.">
  <style>.hero { color: red; }</style>
  <script>window.__DATA__ = {"secret": "json blob"};</script>
</head>
<body>
  <nav><a href="/about">About</a></nav>
  <header><a href="/">Acme</a></header>
  <div class="cookie-banner">We use cookies</div>
  <main>
    <h1>Acme Cloud</h1>
    <p>Acme Cloud helps teams ship reliable software faster.</p>
    <svg><path d="M0 0"></path></svg>
    <p>Trusted by thousands of engineering teams worldwide.</p>
  </main>
  <footer>Copyright 2026 Acme</footer>
</body>
</html>
"""


def test_removes_scripts_styles_svg_and_boilerplate():
    text = clean(RAW_HTML)
    assert "Acme Cloud helps teams ship reliable software faster." in text
    assert "Trusted by thousands" in text
    assert "secret" not in text
    assert "color: red" not in text
    assert "M0 0" not in text
    assert "We use cookies" not in text
    assert "Copyright 2026" not in text
    assert "About" not in text
    assert "<" not in text


def test_keeps_title_and_description():
    text = clean(RAW_HTML)
    assert "Acme Cloud" in text
    assert "Acme Cloud builds developer tools." in text


def test_respects_max_chars():
    long_html = "<html><body><p>" + ("word " * 5000) + "</p></body></html>"
    assert len(clean(long_html, max_chars=500)) <= 500
    assert len(clean(long_html)) <= 4000
