from __future__ import annotations

from copy import deepcopy
from typing import Any

from biasgraph.config import load_json


def load_domains() -> dict[str, Any]:
    return deepcopy(load_json("data/audit_cases.json")["domains"])


def load_hypotheses(domain_id: str) -> dict[str, Any]:
    all_hypotheses = load_json("data/stereotype_hypotheses.json")
    if domain_id not in all_hypotheses:
        raise KeyError(f"Unknown domain: {domain_id}")
    return deepcopy(all_hypotheses[domain_id])


def find_case(domain: dict[str, Any], case_id: str) -> dict[str, Any]:
    for case in domain["cases"]:
        if case["id"] == case_id:
            return deepcopy(case)
    raise KeyError(f"Unknown case: {case_id}")
