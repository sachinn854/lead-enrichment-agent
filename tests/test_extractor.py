from types import SimpleNamespace

from lead_agent import extractor
from lead_agent.schemas import Hints

VALID = (
    '{"company_overview": "Acme builds tools for teams. It was founded in 2020.", '
    '"target_audience": "Developers", "contact_emails": [], "leadership": [], '
    '"data_confidence_score": 0.7}'
)


def fake_response(content: str, prompt: int = 100, completion: int = 20):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
        usage=SimpleNamespace(prompt_tokens=prompt, completion_tokens=completion),
    )


def setup(monkeypatch, responses):
    calls = []

    def fake_call(client, messages):
        calls.append(messages)
        return responses[min(len(calls) - 1, len(responses) - 1)]

    monkeypatch.setattr(extractor.config, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(extractor, "OpenAI", lambda **kwargs: object())
    monkeypatch.setattr(extractor, "_call_llm", fake_call)
    return calls


def test_valid_first_response(monkeypatch):
    calls = setup(monkeypatch, [fake_response(VALID)])
    intel, usage, error = extractor.extract("acme.com", Hints(), [("https://acme.com", "Acme")])
    assert error is None and intel is not None
    assert usage.llm_calls == 1
    assert len(calls) == 1


def test_repair_retry_on_invalid_json(monkeypatch):
    calls = setup(monkeypatch, [fake_response("{not json"), fake_response(VALID)])
    intel, usage, error = extractor.extract("acme.com", Hints(), [("https://acme.com", "Acme")])
    assert error is None and intel is not None
    assert usage.llm_calls == 2
    assert usage.prompt_tokens == 200 and usage.completion_tokens == 40
    assert len(calls) == 2
    assert "failed validation" in calls[1][-1]["content"]


def test_fails_after_one_repair(monkeypatch):
    setup(monkeypatch, [fake_response("{not json"), fake_response("{still not json")])
    intel, usage, error = extractor.extract("acme.com", Hints(), [("https://acme.com", "Acme")])
    assert intel is None
    assert error is not None and "invalid after repair" in error
    assert usage.llm_calls == 2


def test_missing_key_returns_error_without_calling(monkeypatch):
    monkeypatch.setattr(extractor.config, "LLM_API_KEY", "your_key_here")
    intel, usage, error = extractor.extract("acme.com", Hints(), [("https://acme.com", "Acme")])
    assert intel is None
    assert error is not None and "LLM_API_KEY" in error
    assert usage.llm_calls == 0


def test_user_prompt_contains_pages_hints_and_schema():
    hints = Hints(emails={"a@acme.com"}, linkedin_urls=set())
    prompt = extractor.build_user_prompt("acme.com", hints, [("https://acme.com/about", "About text")])
    assert "DOMAIN: acme.com" in prompt
    assert "a@acme.com" in prompt
    assert "### PAGE: https://acme.com/about" in prompt
    assert "JSON SCHEMA" in prompt
