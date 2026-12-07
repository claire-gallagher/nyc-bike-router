"""Run the offline route cases in cases.jsonl and print a pass/fail table. STUB.

Run: uv run evals/run_evals.py
"""

import json
from pathlib import Path

CASES = Path(__file__).with_name("cases.jsonl")


def load_cases() -> list[dict]:
    return [json.loads(line) for line in CASES.read_text().splitlines() if line.strip()]


def run_case(case: dict) -> dict:
    """Plan the case's route with its profile and apply the deterministic checks. TODO."""
    raise NotImplementedError


if __name__ == "__main__":
    for case in load_cases():
        print(case["id"], run_case(case))
