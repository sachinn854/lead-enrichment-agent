"""Token usage to USD conversion using the editable price table in config."""
import logging

from lead_agent import config

logger = logging.getLogger(__name__)


def _price_for(model: str) -> tuple[float, float] | None:
    name = model.lower()
    if name.endswith(":free"):
        return None
    for key, price in config.PRICING.items():
        if key in name:
            return price
    return None


def estimate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    price = _price_for(model)
    if price is None:
        logger.info("No price entry for model %s; cost recorded as 0.0", model)
        return 0.0
    input_per_m, output_per_m = price
    cost = (prompt_tokens / 1_000_000) * input_per_m + (completion_tokens / 1_000_000) * output_per_m
    return round(cost, 6)
