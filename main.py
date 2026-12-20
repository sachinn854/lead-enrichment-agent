"""CLI entry point: run the agent, write output.json, print a summary table."""
import argparse
import json
import logging
import sys
from pathlib import Path

from lead_agent.pipeline import run_all
from lead_agent.schemas import RunOutput

DEFAULT_DOMAINS = ["postman.com", "supabase.com", "vapi.ai"]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Autonomous lead enrichment agent")
    parser.add_argument(
        "--domains",
        nargs="+",
        default=DEFAULT_DOMAINS,
        help="Company domains to enrich (default: postman.com supabase.com vapi.ai)",
    )
    parser.add_argument(
        "--output",
        default="output/output.json",
        help="Where to write the JSON result (default: output/output.json)",
    )
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    parser.add_argument(
        "--enable-search",
        action="store_true",
        help="Bonus: use Tavily to look up missing LinkedIn URLs (needs TAVILY_API_KEY)",
    )
    return parser.parse_args(argv)


def write_output(run: RunOutput, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(run.model_dump_json(indent=2), encoding="utf-8")


def print_summary(run: RunOutput) -> None:
    header = f"{'DOMAIN':<28}{'STATUS':<10}{'PAGES':<7}{'TOKENS':<9}{'COST (USD)':<12}{'CONFIDENCE':<10}"
    print(header)
    print("-" * len(header))
    for r in run.results:
        tokens = r.usage.prompt_tokens + r.usage.completion_tokens
        print(
            f"{r.domain:<28}{r.status:<10}{len(r.pages_fetched):<7}{tokens:<9}"
            f"{r.usage.estimated_cost_usd:<12.6f}{r.data_confidence_score:<10.2f}"
        )
    totals = run.totals
    print("-" * len(header))
    print(
        f"{'TOTAL':<28}{'':<10}{'':<7}"
        f"{totals.prompt_tokens + totals.completion_tokens:<9}"
        f"{totals.estimated_cost_usd:<12.6f}"
    )
    print(f"\nLLM calls: {totals.llm_calls} | model: {run.model}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )
    run = run_all(args.domains, enable_search=args.enable_search)
    output_path = Path(args.output)
    write_output(run, output_path)
    print_summary(run)
    print(f"Wrote {output_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
