"""Score the router. Usage: python scripts/evaluate_router.py [--split dev|test] [--errors]"""
import argparse
import re
import time
from collections import defaultdict

from idre.data import is_background, load_all
from idre.router import Router

ALL = {"DS001", "DS002", "DS003", "DS004"}
PLACE = re.compile(r"\bregions?\b|\b(Bengaluru|Mumbai|Delhi|Kolkata)\b")
ABSENT = re.compile(r"registered|joined|newest|customer category|incomplete profile"
                    r"|profiles were updated|new customers", re.I)


def outdated(case):
    """Why a v1 label cannot be compared with the v2 schema and definitions, if so."""
    sources = set(case.label["selected_datasource_ids"])
    text = " ".join([case.prompt, *[t for t in case.history if not is_background(t)]])
    if PLACE.search(text) and sources and "DS001" not in sources:
        return "region exists only in DS001"
    if (re.search(r"Product [A-Z]\b", " ".join([case.prompt, *case.history]))
            and "DS004" in sources and "DS002" not in sources):
        return "product lookup is now a step"
    if ABSENT.search(case.prompt):
        return "field not in the v2 schema"
    return None


def macro_f1(pairs):
    scores = []
    for label in {t for t, _ in pairs}:
        hits = sum(t == p == label for t, p in pairs)
        wrong = sum((t == label) != (p == label) for t, p in pairs)
        scores.append(2 * hits / (2 * hits + wrong))
    return sum(scores) / len(scores)


def report(title, cases, router, full_labels, errors):
    exact, groups, strategy, mode = [], defaultdict(list), [], []
    per_source = defaultdict(list)
    for case in cases:
        plan = router.route(case.prompt, case.history, allowed_sources=ALL)
        label = case.label
        want, got = set(label["selected_datasource_ids"]), set(plan.selected_datasource_ids)
        ok = want == got and label["requires_clarification"] == (
            plan.retrieval_strategy == "CLARIFICATION_REQUIRED")
        exact.append(ok)
        groups[case.group].append(ok)
        for source in sorted(ALL):
            per_source[source].append((source in want, source in got))
        if full_labels:
            strategy.append((label["retrieval_strategy"], plan.retrieval_strategy))
            ok = ok and strategy[-1][0] == strategy[-1][1]
        # v1 predates the rule that a product-name lookup makes a plan sequential.
        if len(want) > 1 and want == got and (full_labels or "purpose" not in plan.steps[0]):
            mode.append((label["execution_mode"], plan.execution_mode))
            ok = ok and mode[-1][0] == mode[-1][1]
        if errors and not ok:
            print(f"  {case.case_id} {case.prompt} {case.history}\n"
                  f"     want {sorted(want)} {label['retrieval_strategy']} "
                  f"{label['execution_mode']}\n"
                  f"     got  {plan.selected_datasource_ids} {plan.retrieval_strategy} "
                  f"{plan.execution_mode}")
    pairs = [p for source in per_source.values() for p in source]
    f1 = [2 * sum(a and b for a, b in s) / sum(a + b for a, b in s)
          for s in per_source.values() if any(a for a, _ in s)]
    family = [sum(g) / len(g) for g in groups.values()]
    print(f"\n{title}: {len(cases)} cases, {len(groups)} groups")
    print(f"  exact sources and status   {sum(exact) / len(exact):.1%}")
    print(f"  same, averaged by group    {sum(family) / len(family):.1%}")
    print(f"  per-source macro-F1        {sum(f1) / len(f1):.3f}")
    print(f"  source recall              "
          f"{sum(a and b for a, b in pairs) / sum(a for a, _ in pairs):.1%}")
    if strategy:
        right = sum(a == b for a, b in strategy)
        print(f"  strategy                   {right}/{len(strategy)}"
              f" (macro-F1 {macro_f1(strategy):.3f})")
    if mode:
        print(f"  mode, when sources correct {sum(a == b for a, b in mode)}/{len(mode)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test"], default="dev")
    parser.add_argument("--errors", action="store_true")
    args = parser.parse_args()
    cases = load_all(args.split)
    router = Router()
    current = [c for c in cases if c.dataset != "v1" and not c.has_placeholder]
    old = [c for c in cases if c.dataset == "v1"]
    usable = [c for c in old if not outdated(c)]
    print(f"split: {args.split}. Labels are unreviewed (v2) or use old definitions (v1).")
    print(f"excluded: {sum(c.has_placeholder for c in cases)} cases with placeholders, "
          f"{len(old) - len(usable)} outdated v1 cases")
    report("v2.2 and policy cases", current, router, True, args.errors)
    report("v1, sources and status only", usable, router, False, args.errors)
    times = []
    for case in cases[:200]:
        start = time.perf_counter()
        router.route(case.prompt, case.history, allowed_sources=ALL)
        times.append(time.perf_counter() - start)
    print(f"\nrouting time p95: {sorted(times)[int(len(times) * 0.95)] * 1000:.1f} ms")


if __name__ == "__main__":
    main()
