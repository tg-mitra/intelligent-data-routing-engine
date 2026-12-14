"""Registered sources, their entities and the words that describe them."""
import json
import re
from collections import deque
from dataclasses import dataclass
from pathlib import Path

import yaml

INSTALLATION = Path(__file__).resolve().parents[2] / "config/installation"


def stem(word):
    """Reduce a word to a rough root, so that 'purchases' matches 'purchased'."""
    word = word.lower()
    if word == "issued":      # not the same thing as "issues"
        return word
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    for suffix in ("ing", "ed", "es", "s", "e"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3 and not word.endswith("ss"):
            return word[:-len(suffix)]
    return word


def words(text):
    return re.findall(r"[a-z0-9]+", text.lower().replace("_", " "))


@dataclass(frozen=True)
class Entity:
    source_id: str
    name: str
    description: str
    fields: dict
    terms: frozenset       # stems describing the entity itself
    field_terms: dict      # stems -> field name
    stats: dict


@dataclass(frozen=True)
class Source:
    source_id: str
    name: str
    is_vector: bool
    active: bool
    description: str
    entities: dict


class Registry:
    def __init__(self, sources, relationships, id_prefixes, versions=None):
        self.sources = sources
        self.relationships = relationships
        self.id_prefixes = id_prefixes
        self.versions = versions or {}

    @classmethod
    def load(cls, folder=INSTALLATION):
        folder = Path(folder)
        catalogue = json.loads((folder / "datasources.json").read_text(encoding="utf-8"))
        model = json.loads((folder / "IDRE_Data_Model_and_Relationships.json")
                           .read_text(encoding="utf-8"))
        extra = yaml.safe_load((folder / "business_terms.yaml").read_text(encoding="utf-8"))
        stats = {(s["datasource_id"], s["entity"]): s for s in catalogue["entity_statistics"]}
        registered = {s["datasource_id"]: s for s in catalogue["datasources"]}
        described = {s["datasource_id"]: s for s in model["datasources"]}
        if registered.keys() != described.keys():
            raise ValueError("datasources.json and the data model list different sources")
        links = [tuple((r[end]["datasource_id"], r[end]["entity"], r[end]["field"])
                       for end in ("from", "to")) for r in model["relationships"]]
        foreign = {start for start, _ in links}
        sources = {}
        for source_id, info in registered.items():
            entities = {}
            for item in described[source_id]["entities"]:
                name = item["name"]
                fields = {f["name"]: f for f in item.get("columns") or item["fields"]}
                own = [name] + extra.get(source_id, {}).get(name, [])
                field_terms = {}
                for field_name, field in fields.items():
                    # Links and tenant fields describe other entities, not this one.
                    if field_name == "tenant_id" or (source_id, name, field_name) in foreign:
                        continue
                    for term in [field_name, *field["business_terms"]]:
                        field_terms.setdefault(tuple(map(stem, words(term))), field_name)
                entities[name] = Entity(
                    source_id, name, item["description"], fields,
                    frozenset(tuple(map(stem, words(t))) for t in own), field_terms,
                    stats.get((source_id, name), {}))
            sources[source_id] = Source(
                source_id, info["name"], info["type"] == "VECTOR_DB",
                info.get("status", "ACTIVE") == "ACTIVE", info["description"], entities)
        prefixes = {name: example.split("-")[0] for name, example
                    in model["identifier_conventions"]["examples"].items()}
        versions = {"data_model": model["version"],
                    "business_terms": f"{extra['version']} {extra['status']}"}
        return cls(sources, links, prefixes, versions)

    def subset(self, allowed):
        """The same registry limited to active sources the user may access."""
        kept = {k: s for k, s in self.sources.items() if k in allowed and s.active}
        links = [r for r in self.relationships if r[0][0] in kept and r[1][0] in kept]
        return Registry(kept, links, self.id_prefixes, self.versions)

    def mentions(self, text):
        """Positions of identifiers given in full, such as "product ID PROD-1001"."""
        prefixes = "|".join(map(re.escape, self.id_prefixes.values()))
        return [m.span() for m in re.finditer(
            rf"\b(?:\w+ ID )?(?:{prefixes})-\d+\b", text, re.I)]

    def entities(self):
        return [e for s in self.sources.values() for e in s.entities.values()]

    def join_path(self, from_source, to_source, from_entities=(), to_entities=()):
        """Shortest chain of relationships between two sources, or None.

        Prefers the entities the request mentions, then falls back to any entity.
        """
        if from_entities or to_entities:
            path = self._search(from_source, to_source, from_entities, to_entities)
            if path is not None:
                return path
        return self._search(from_source, to_source, (), ())

    def _search(self, from_source, to_source, from_entities, to_entities):
        starts = from_entities or self.sources[from_source].entities
        queue = deque(((from_source, name), []) for name in starts)
        seen = {node for node, _ in queue}
        while queue:
            node, path = queue.popleft()
            if node[0] == to_source and (not to_entities or node[1] in to_entities):
                return path
            for a, b in self.relationships:
                for start, end in ((a, b), (b, a)):
                    if start[:2] == node and end[:2] not in seen:
                        seen.add(end[:2])
                        queue.append((end[:2], path + [f"{'.'.join(start)} = {'.'.join(end)}"]))
        return None
