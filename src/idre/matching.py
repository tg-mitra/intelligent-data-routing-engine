"""Find which registered entities a piece of text talks about."""
import re
from dataclasses import dataclass

import numpy as np

from .registry import stem

TOKEN = re.compile(r"[A-Za-z0-9]+(?:-\d+)?")
NAMED_PRODUCT = re.compile(r"\bProduct (?!ID\b)[A-Z0-9]\w*\b")
_REFERENCE = {"the", "this", "that", "same", "new", "premium", "its"}
_ATTRIBUTE = {"details", "detail", "status", "records", "list", "data", "information", "history"}


@dataclass(frozen=True)
class Match:
    source_id: str
    entity: str
    field: str | None     # None when the entity itself is mentioned
    text: str
    start: int


def find_matches(text, registry):
    """Match the longest registered terms first. Each word is used once."""
    # A name or an ID points to one record. It is not a request for that kind of record.
    blocked = [m.span() for m in NAMED_PRODUCT.finditer(text)] + registry.mentions(text)
    tokens = [m for m in TOKEN.finditer(text)
              if not any(a <= m.start() < b for a, b in blocked)]
    stems = [stem(t.group()) for t in tokens]
    index = {}
    for entity in registry.entities():
        for term in entity.terms:
            index.setdefault(term, set()).add((entity.source_id, entity.name, None))
        for term, field in entity.field_terms.items():
            index.setdefault(term, set()).add((entity.source_id, entity.name, field))
    found, used = [], set()
    for size in range(max(map(len, index), default=0), 0, -1):
        for i in range(len(stems) - size + 1):
            span = range(i, i + size)
            targets = index.get(tuple(stems[i:i + size]))
            if not targets or used & set(span):
                continue
            # A word that fits several sources, such as "category", says nothing on its own.
            if len({t[0] for t in targets}) > 1:
                continue
            used |= set(span)
            source_id, name, field = sorted(
                targets, key=lambda t: (t[2] is not None, t[1], t[2] or ""))[0]
            found.append((i, size, Match(source_id, name, field,
                                         text[tokens[i].start():tokens[i + size - 1].end()],
                                         tokens[i].start())))
    found.sort(key=lambda f: f[0])
    kept = []
    for position, (i, size, match) in enumerate(found):
        word = tokens[i].group().lower()
        singular = size == 1 and stem(match.entity) == stem(word) and not word.endswith("s")
        if singular:
            follower = found[position + 1] if position + 1 < len(found) else None
            describes_next = (follower and follower[0] - i <= 2
                              and follower[2].entity != match.entity)
            following = tokens[i + 1].group().lower() if i + 1 < len(tokens) else ""
            refers_back = (i > 0 and tokens[i - 1].group().lower() in _REFERENCE
                           and following not in _ATTRIBUTE)
            if describes_next or refers_back:
                continue     # "customer complaints", "the new product"
        kept.append(match)
    return kept


class SentenceEmbedder:
    """Loads the pretrained model on first use."""

    def __init__(self, name="sentence-transformers/all-MiniLM-L6-v2", device="cpu"):
        self.name, self.device, self._model = name, device, None

    def __call__(self, texts):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(self.name, device=self.device)
        return self._model.encode(list(texts), normalize_embeddings=True,
                                  show_progress_bar=False)


class SemanticIndex:
    """One vector per table or collection, because the model truncates long text."""

    def __init__(self, registry, embed):
        self.embed = embed
        self.owners = [(e.source_id, e.name) for e in registry.entities()]
        self.vectors = np.asarray(embed([self._describe(registry, e)
                                         for e in registry.entities()]))

    @staticmethod
    def _describe(registry, entity):
        terms = sorted({" ".join(term) for term in entity.terms})
        fields = [f.replace("_", " ") for f in entity.fields if f != "tenant_id"]
        source = registry.sources[entity.source_id].description
        return (f"{entity.name.replace('_', ' ')}: {entity.description} {source} "
                f"{', '.join(terms)}. {', '.join(fields)}")

    def best(self, text, allowed):
        """Highest similarity per allowed source, as {source: (score, entity)}."""
        scores = self.vectors @ np.asarray(self.embed([text]))[0]
        result = {}
        for (source_id, name), score in zip(self.owners, scores):
            if source_id in allowed and score > result.get(source_id, (-2, ""))[0]:
                result[source_id] = (float(score), name)
        return result
