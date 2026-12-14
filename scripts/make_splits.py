"""Create the locked development/test split. Refuses to replace an existing one."""
import json
import sys
from collections import Counter

from idre import data

if data.SPLITS.exists():
    sys.exit(f"{data.SPLITS} already exists. The test set is locked.")
cases = [c for name in data.DATASETS for c in data.load_cases(name)]
data.assign_groups(cases)
splits = data.make_splits(cases)
saved = {
    "version": "1",
    "prompt_hash": data.prompt_hash(),
    "cases": {k: {"group": c.group, "split": splits[k]}
              for c in cases for k in [c.case_id + "@" + c.dataset]},
}
data.SPLITS.write_text(json.dumps(saved, indent=1) + "\n", encoding="utf-8")
print(Counter((c.dataset, splits[c.case_id + "@" + c.dataset]) for c in cases))
