from lead_agent.cost import estimate_cost


def test_known_model_price():
    assert estimate_cost("gpt-4o-mini", 1_000_000, 1_000_000) == 0.75
    assert estimate_cost("openai/gpt-4o-mini", 1_000_000, 1_000_000) == 0.75


def test_free_and_unknown_models_cost_zero():
    assert estimate_cost("z-ai/glm-5.3:free", 1_000_000, 1_000_000) == 0.0
    assert estimate_cost("some-unknown-model", 1_000_000, 1_000_000) == 0.0
