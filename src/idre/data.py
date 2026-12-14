"""Load prompt sets, remove repeated copies, and keep related prompts in one split."""
import hashlib
import json
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASETS = {
    "v1": ROOT / "datasets/raw/IDRE_Validation_Prompts_500.validated.json",
    "v2": ROOT / "datasets/review/IDRE_Validation_Prompts_500_v2.2_draft.json",
    "policy": ROOT / "datasets/review/IDRE_Policy_Test_Cases_v1.1_draft.json",
}
SPLITS = ROOT / "datasets/processed/splits.json"

_COPY_SUFFIX = re.compile(r"\s*\(review case HV-?\d+\)", re.I)
_PLACEHOLDER = re.compile(r"\{\w+\}")
_MASKS = [
    (re.compile(r"\bproduct (id )?(prod-\d+|[a-z])\b"), " productname "),
    (re.compile(r"\b(january|february|march|april|may|june|july|august|september|october"
                r"|november|december)\b"), " timeref "),
    (re.compile(r"\b(this|last|next|previous|the previous|the last)( \w+)? "
                r"(days?|weeks?|months?|quarters?|years?)\b"), " timeref "),
    (re.compile(r"\b(north|south|east|west)\b( region)?|\b(bengaluru|mumbai|delhi|kolkata"
                r"|chennai|hyderabad|pune)\b"), " placeref "),
    (re.compile(r"\b(delivery|display|quality|battery|software|packaging)\b"), " topicref "),
]
# Opening words of turns that give background rather than ask for data.
_BACKGROUND = re.compile(
    r"^(i |please |the (result|output|information) |this is |limit |focus |use the same "
    r"|include |compare the results with the previous period)", re.I)


@dataclass
class Case:
    """One distinct prompt and history pair."""
    case_id: str
    dataset: str
    prompt: str
    history: list
    category: str
    label: dict
    sample_ids: list = field(default_factory=list)
    group: str = ""
    split: str = ""

    @property
    def has_placeholder(self):
        return bool(_PLACEHOLDER.search(" ".join([self.prompt, *self.history])))


def clean(text):
    return _COPY_SUFFIX.sub("", text).strip()


def is_background(turn):
    return bool(_BACKGROUND.match(turn))


def _key(text):
    return re.sub(r"\W+", " ", clean(text).lower()).strip()


def family_tokens(text):
    text = clean(text).lower()
    for pattern, mask in _MASKS:
        text = pattern.sub(mask, text)
    return frozenset(re.findall(r"[a-z]+", text))


def load_cases(name):
    """Return the distinct cases of one dataset. Copies must carry the same label."""
    records = json.loads(DATASETS[name].read_text(encoding="utf-8"))["records"]
    cases = {}
    for record in records:
        key = (_key(record["prompt"]), tuple(_key(t) for t in record["history"]))
        label = {k: v for k, v in record["human_validation"].items() if k != "reviewer_notes"}
        if key not in cases:
            cases[key] = Case(
                record["sample_id"], name, clean(record["prompt"]), record["history"],
                record.get("scenario_type") or record["scenario_hint"], label)
        elif cases[key].label != label:
            raise ValueError(f"{record['sample_id']} repeats {cases[key].case_id} "
                             "with a different label")
        cases[key].sample_ids.append(record["sample_id"])
    return list(cases.values())


def assign_groups(cases, similarity=0.8):
    """Join near-identical prompts, and follow-ups with the request they refer to."""
    parent = {}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def family(text):
        tokens = family_tokens(text)
        parent.setdefault(tokens, tokens)
        return tokens

    for case in cases:
        own = family(case.prompt)
        for turn in case.history:
            if not is_background(turn):
                parent[find(family(turn))] = find(own)
    families = list(parent)
    for i, a in enumerate(families):
        for b in families[i + 1:]:
            if len(a & b) >= similarity * len(a | b):
                parent[find(b)] = find(a)
    for case in cases:
        root = " ".join(sorted(find(family(case.prompt))))
        case.group = hashlib.sha256(root.encode()).hexdigest()[:10]


def make_splits(cases, test_share=0.15, seed=20261214):
    """Choose whole groups for the test set, balanced over dataset and category."""
    groups = defaultdict(list)
    for case in cases:
        groups[case.group].append(case)
    total = Counter((c.dataset, c.category) for c in cases)
    target = {k: max(1, round(n * test_share)) for k, n in total.items()}
    chosen, test = Counter(), set()
    order = sorted(groups)
    random.Random(seed).shuffle(order)
    order.sort(key=lambda g: len(groups[g]))
    for stratum in sorted(total, key=lambda k: total[k]):
        for group in order:
            if chosen[stratum] >= target[stratum]:
                break
            added = Counter((c.dataset, c.category) for c in groups[group])
            if group in test or not added[stratum]:
                continue
            if any(chosen[k] + n > max(5, 1.5 * target[k]) for k, n in added.items()):
                continue
            # Never move every example of a category into the test set.
            if any(total[k] > 1 and chosen[k] + n >= total[k] for k, n in added.items()):
                continue
            test.add(group)
            chosen += added
    return {c.case_id + "@" + c.dataset: "test" if c.group in test else "dev" for c in cases}


def prompt_hash():
    """Fingerprint of prompts and histories only, so label review does not break the split."""
    digest = hashlib.sha256()
    for name in DATASETS:
        for case in load_cases(name):
            digest.update(json.dumps([name, case.case_id, case.prompt, case.history]).encode())
    return digest.hexdigest()


def load_all(split=None):
    """Load every dataset with its saved split. Fails if prompts changed since it was made."""
    saved = json.loads(SPLITS.read_text(encoding="utf-8"))
    if saved["prompt_hash"] != prompt_hash():
        raise ValueError("Prompts changed since the split was made. Make a new split version.")
    cases = [c for name in DATASETS for c in load_cases(name)]
    for case in cases:
        entry = saved["cases"][case.case_id + "@" + case.dataset]
        case.group, case.split = entry["group"], entry["split"]
    return [c for c in cases if split in (None, c.split)]
