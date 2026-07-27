#!/usr/bin/env python3
"""Evaluation harness — two kinds of eval cases, both against
data/eval_cases.jsonl:

  classification   exact-match against classify.py output; scored per-field
                    (category/risk_level/urgency) plus an overall
                    all-fields-match rate. Category is the load-bearing
                    field (it drives routing); risk/urgency are graded but
                    treated as softer signals — real support messages are
                    often genuinely ambiguous on those two.
  response_quality  runs the mini-pipeline (classify -> kb_retrieve ->
                    draft) then a cheap LLM-judge call scores the draft
                    against a rubric of pass/fail criteria.

Writes data/eval_report.json and prints a summary table.

Usage:
    python tools/evaluations.py
"""
import json

from classify import classify_message
from config import ROOT, get
from db import DB_PATH
from kb_retrieval import retrieve as kb_retrieve
from llm_client import structured_call
from mock_llm import mock_classify

EVAL_CASES_PATH = ROOT / "data" / "eval_cases.jsonl"
REPORT_PATH = DB_PATH.parent / "eval_report.json"

JUDGE_SCHEMA = {
    "type": "object",
    "properties": {
        "criteria": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "criterion": {"type": "string"},
                    "pass": {"type": "boolean"},
                },
                "required": ["criterion", "pass"],
                "additionalProperties": False,
            },
        },
        "overall_pass": {"type": "boolean"},
    },
    "required": ["criteria", "overall_pass"],
    "additionalProperties": False,
}

JUDGE_SYSTEM = """You are grading a draft customer-support reply against a rubric. For \
each criterion, decide pass/fail based only on the reply text provided. Be strict: a \
criterion only passes if the reply clearly satisfies it."""


def load_cases():
    cases = []
    with open(EVAL_CASES_PATH) as f:
        for line in f:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


def run_classification_evals(cases):
    results = []
    for case in cases:
        predicted = classify_message(case["message"], case["channel"])
        if predicted is None:
            results.append({"id": case["id"], "error": "classification failed"})
            continue
        expected = case["expected"]
        field_matches = {
            field: predicted.get(field) == expected[field] for field in expected
        }
        results.append({
            "id": case["id"],
            "predicted": {k: predicted.get(k) for k in expected},
            "expected": expected,
            "field_matches": field_matches,
            "all_match": all(field_matches.values()),
        })
    return results


def judge_response(message, reply_text, rubric):
    if get("MOCK_LLM", "").lower() == "true":
        criteria = [{"criterion": c, "pass": len(reply_text) > 20} for c in rubric]
        return {"criteria": criteria, "overall_pass": all(c["pass"] for c in criteria)}

    model = get("JUDGE_MODEL", "claude-haiku-4-5-20251001")
    user = (
        f"Customer message:\n{message}\n\n"
        f"Draft reply:\n{reply_text}\n\n"
        f"Rubric:\n" + "\n".join(f"- {c}" for c in rubric)
    )
    return structured_call(model, JUDGE_SYSTEM, user, JUDGE_SCHEMA, max_tokens=512)


def run_response_quality_evals(cases):
    from draft_response import draft_reply

    results = []
    for case in cases:
        classification = classify_message(case["message"], case["channel"])
        if classification is None:
            results.append({"id": case["id"], "error": "classification failed"})
            continue
        query = " ".join([classification["category"], classification["requested_action"], case["message"]])
        kb_snippets = kb_retrieve(query)
        draft = draft_reply(case["message"], classification, kb_snippets, record=None)
        if draft is None:
            results.append({"id": case["id"], "error": "drafting failed"})
            continue
        judged = judge_response(case["message"], draft["reply_text"], case["rubric"])
        results.append({
            "id": case["id"],
            "reply_text": draft["reply_text"],
            "judged": judged,
        })
    return results


def summarize(classification_results, response_results):
    fields = ["category", "risk_level", "urgency"]
    field_accuracy = {}
    scored = [r for r in classification_results if "field_matches" in r]
    for field in fields:
        matches = [r["field_matches"][field] for r in scored]
        field_accuracy[field] = sum(matches) / len(matches) if matches else None
    overall_accuracy = (
        sum(r["all_match"] for r in scored) / len(scored) if scored else None
    )

    judged = [r for r in response_results if "judged" in r and r["judged"]]
    response_pass_rate = (
        sum(1 for r in judged if r["judged"]["overall_pass"]) / len(judged) if judged else None
    )

    return {
        "classification": {
            "n_cases": len(classification_results),
            "field_accuracy": field_accuracy,
            "overall_accuracy": overall_accuracy,
        },
        "response_quality": {
            "n_cases": len(response_results),
            "overall_pass_rate": response_pass_rate,
        },
    }


def main():
    cases = load_cases()
    classification_cases = [c for c in cases if c["type"] == "classification"]
    response_cases = [c for c in cases if c["type"] == "response_quality"]

    classification_results = run_classification_evals(classification_cases)
    response_results = run_response_quality_evals(response_cases)
    summary = summarize(classification_results, response_results)

    report = {
        "summary": summary,
        "classification_results": classification_results,
        "response_quality_results": response_results,
    }
    REPORT_PATH.write_text(json.dumps(report, indent=2, default=str))

    print(f"Classification ({summary['classification']['n_cases']} cases):")
    for field, acc in summary["classification"]["field_accuracy"].items():
        print(f"  {field}: {acc:.0%}" if acc is not None else f"  {field}: n/a")
    overall = summary["classification"]["overall_accuracy"]
    print(f"  all-fields-match: {overall:.0%}" if overall is not None else "  all-fields-match: n/a")

    print(f"\nResponse quality ({summary['response_quality']['n_cases']} cases):")
    rate = summary["response_quality"]["overall_pass_rate"]
    print(f"  pass rate: {rate:.0%}" if rate is not None else "  pass rate: n/a")

    print(f"\nFull report: {REPORT_PATH}")


if __name__ == "__main__":
    main()
