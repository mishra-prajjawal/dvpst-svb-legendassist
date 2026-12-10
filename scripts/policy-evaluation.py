"""Score versioned policy decisions against independently labeled case expectations."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit


def index(rows: list[dict], label: str) -> dict[str, dict]:
    result = {}
    for row in rows:
        case_id = row["id"]
        if not isinstance(case_id, str) or not case_id or case_id in result:
            raise ValueError(f"Invalid or duplicate {label} case identifier")
        result[case_id] = row
    return result


def evaluate(labels: list[dict], observed: list[dict], release: bool) -> dict:
    expected, actual = index(labels, "expected"), index(observed, "observed")
    if not expected or expected.keys() != actual.keys():
        raise ValueError("Expected and observed case sets must match exactly")

    correct = false_approvals = limited_cases = covered = claims = unsupported_conditions = unknown_sources = 0
    supported_cases = correct_supported = held_out_correct = 0
    mismatches = []
    for case_id, label in expected.items():
        result = actual[case_id]
        decision_ok = result["outcome"] == label["outcome"] and result["action"] == label["action"]
        decision_ok &= all(result.get(field) == label[field] for field in ("action_url", "document") if field in label)
        correct += int(decision_ok)
        held_out_correct += int(decision_ok and label.get("partition") == "held-out")
        if label["outcome"] in {"ROUTE_AVAILABLE", "ROUTE_WITH_REQUIREMENTS"}:
            supported_cases += 1
            correct_supported += int(decision_ok)
        unsupported = label["outcome"] != "ROUTE_AVAILABLE"
        limited_cases += int(unsupported)
        false_approvals += int(unsupported and result["outcome"] == "ROUTE_AVAILABLE")

        required_urls = set(label.get("evidence_urls", []))
        allowed_urls = required_urls | set(label.get("optional_evidence_urls", []))
        sources = set(result["evidence_urls"])
        if any(urlsplit(url).scheme != "https" for url in allowed_urls):
            raise ValueError("Expected evidence requires an official HTTPS source")
        claims += len(required_urls)
        matched = len(required_urls & sources)
        conditions = label.get("conditions", {})
        for phrase, source in conditions.items():
            if source not in allowed_urls:
                raise ValueError("Expected condition references an undeclared source")
            claims += 1
            matched += int(any(phrase.casefold() in item["text"].casefold() and source in item["sources"]
                               for item in result["conditions"]))
        covered += matched
        extra = sources - allowed_urls
        unknown_sources += len(extra)
        unsupported = sum(not any(phrase.casefold() in item["text"].casefold() and source in item["sources"]
                                  for phrase, source in conditions.items()) for item in result["conditions"])
        unsupported_conditions += unsupported
        if not decision_ok or matched != len(required_urls) + len(conditions) or unsupported or extra:
            mismatches.append(case_id)

    reviewed = sum(isinstance(row.get("review_id"), str) and bool(row["review_id"].strip()) for row in labels)
    held_out = sum(row.get("partition") == "held-out" for row in labels)
    labeled_partitions = sum(row.get("partition") in ("development", "held-out") for row in labels)
    profiles = {json.dumps(row["input_profile"], sort_keys=True) for row in labels
                if isinstance(row.get("input_profile"), dict) and row["input_profile"]}
    meets_metrics = (correct * 10 >= len(labels) * 9 and false_approvals == 0 and covered == claims
                     and unsupported_conditions == 0 and unknown_sources == 0)
    meets_release_size = (len(labels) >= 50 and reviewed == len(labels) and len(profiles) == len(labels)
                          and labeled_partitions == len(labels) and held_out >= 30)
    meets_release_recall = supported_cases > 0 and correct_supported * 5 >= supported_cases * 4 and claims > 0
    return {
        "cases": len(labels), "reviewed_cases": reviewed, "correct_next_actions": correct,
        "held_out_cases": held_out, "held_out_correct_next_actions": held_out_correct,
        "supported_cases": supported_cases, "correct_supported_routes": correct_supported,
        "restricted_cases": limited_cases, "false_unconditional_approvals": false_approvals,
        "material_claims_covered": covered, "material_claims_expected": claims,
        "unsupported_conditions": unsupported_conditions, "undeclared_sources": unknown_sources,
        "case_mismatches": mismatches,
        "passed": meets_metrics and (not release or meets_release_size and meets_release_recall),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("labels", type=Path)
    parser.add_argument("observations", type=Path)
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()
    labels = json.loads(args.labels.read_text(encoding="utf-8"))["cases"]
    with args.observations.open(encoding="utf-8") as stream:
        reports = [json.loads(line)["policy_evaluation"] for line in stream if line.startswith('{"policy_evaluation":')]
    if len(reports) != 1:
        parser.error("Supply a run containing one sanitized policy evaluation report")
    result = evaluate(labels, reports[0], args.release)
    print(json.dumps(result), flush=True)
    raise SystemExit(0 if result["passed"] else 1)


if __name__ == "__main__":
    main()
