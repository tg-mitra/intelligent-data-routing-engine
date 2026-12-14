"""Write the train/test files and source list for the Hugging Face package.

The locked test cases stay in the test file. Only the sources and the clarification flag are
exported, because the v1 strategy and mode labels use older definitions.
"""
import json
from collections import Counter
from pathlib import Path

import yaml

from evaluate_router import outdated
from idre.data import ROOT, load_all
from idre.registry import INSTALLATION, Registry

TARGET = ROOT.parent / "huggingface_model"
ORIGIN = {"v1": "v1", "v2": "v2.2-draft", "policy": "policy-1.1-draft"}


def rows(split):
    for case in load_all(split):
        if case.has_placeholder or (case.dataset == "v1" and outdated(case)):
            continue
        unclear = case.label["requires_clarification"]
        yield {"id": f"{case.dataset}-{case.case_id}", "prompt": case.prompt,
               "history": case.history,
               "sources": [] if unclear else sorted(case.label["selected_datasource_ids"]),
               "needs_clarification": unclear, "group": case.group,
               "label_origin": ORIGIN[case.dataset]}


def sources():
    extra = yaml.safe_load((INSTALLATION / "business_terms.yaml").read_text(encoding="utf-8"))
    return [{"id": s.source_id, "name": s.name, "type": "vector" if s.is_vector else "sql",
             "description": s.description,
             "entities": [{"name": e.name, "description": e.description,
                           "fields": [f for f in e.fields if f != "tenant_id"],
                           "terms": extra.get(s.source_id, {}).get(e.name, [])}
                          for e in s.entities.values()]}
            for s in Registry.load().sources.values()]


def main():
    (TARGET / "data").mkdir(parents=True, exist_ok=True)
    (TARGET / "sources.json").write_text(
        json.dumps(sources(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    groups = {}
    for split, name in (("dev", "train"), ("test", "test")):
        found = list(rows(split))
        groups[name] = {r["group"] for r in found}
        (TARGET / f"data/{name}.jsonl").write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in found), encoding="utf-8")
        print(name, len(found), "rows,", len(groups[name]), "groups,",
              dict(Counter(r["label_origin"] for r in found)),
              "clarify", sum(r["needs_clarification"] for r in found),
              "no match", sum(not r["sources"] and not r["needs_clarification"] for r in found),
              dict(Counter(s for r in found for s in r["sources"])),
              "with history", sum(bool(r["history"]) for r in found))
    if groups["train"] & groups["test"]:
        raise SystemExit("A prompt group appears in both files.")


if __name__ == "__main__":
    main()
