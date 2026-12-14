"""Check that prompt labels follow the IDRE v2.2 definitions.

Usage: python scripts/validate_prompts.py FILE [FILE ...]
"""
import json
import sys

SQL = {"DS001", "DS002", "DS003"}
VECTOR = {"DS004"}
REASONS = {"MISSING_ENTITY", "UNDEFINED_METRIC", "AMBIGUOUS_TERM", "MISSING_COMPARISON"}
FIELDS = {
    "selected_datasource_ids", "candidate_datasource_ids", "retrieval_strategy",
    "execution_mode", "requires_clarification", "clarification_reason",
    "clarification_question", "reviewer_notes",
}
MULTI = {"MULTI_SOURCE_PARALLEL", "MULTI_SOURCE_SEQUENTIAL"}


def expected_strategy(selected):
    """Strategy implied by the selected sources, or None if none are selected."""
    sql, vector = len(selected & SQL), len(selected & VECTOR)
    if vector:
        return "HYBRID_SQL_VECTOR" if sql else "VECTOR_ONLY"
    if sql:
        return "SQL_ONLY" if sql == 1 else "MULTI_SOURCE_SQL"
    return None


def check(label):
    missing = FIELDS - label.keys()
    if missing:
        return [f"missing fields: {sorted(missing)}"]
    errors = []
    selected = set(label["selected_datasource_ids"])
    candidates = set(label["candidate_datasource_ids"])
    strategy, mode = label["retrieval_strategy"], label["execution_mode"]
    clarify = label["requires_clarification"]
    unknown = (selected | candidates) - SQL - VECTOR
    if unknown:
        errors.append(f"unknown sources: {sorted(unknown)}")
    if clarify != (strategy == "CLARIFICATION_REQUIRED"):
        errors.append("requires_clarification does not match retrieval_strategy")
    if strategy in ("CLARIFICATION_REQUIRED", "NO_MATCH"):
        if selected:
            errors.append(f"{strategy} must not select sources")
        if mode != "NOT_APPLICABLE":
            errors.append(f"{strategy} needs execution_mode NOT_APPLICABLE")
    else:
        if strategy != expected_strategy(selected):
            errors.append(f"{strategy} does not fit sources {sorted(selected)}")
        if (mode not in MULTI) if len(selected) > 1 else (mode != "SINGLE_SOURCE"):
            errors.append(f"{mode} does not fit {len(selected)} source(s)")
    if clarify:
        if label["clarification_reason"] not in REASONS:
            errors.append("clarification_reason is missing or unknown")
        if not label["clarification_question"]:
            errors.append("clarification_question is missing")
    elif label["clarification_reason"] or label["clarification_question"] or candidates:
        errors.append("clarification fields are only for clarification rows")
    return errors


def main(paths):
    failed = 0
    for path in paths:
        with open(path, encoding="utf-8") as handle:
            records = json.load(handle)["records"]
        ids = [r["sample_id"] for r in records]
        bad = [(r["sample_id"], e) for r in records for e in check(r["human_validation"])]
        if len(ids) != len(set(ids)):
            bad.append((path, "duplicate sample_id"))
        for sample_id, error in bad:
            print(f"{sample_id}: {error}")
        print(f"{path}: {len(records)} records, {len(bad)} errors")
        failed += len(bad)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
