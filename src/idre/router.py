"""Untrained baseline router: registered terms, embedding similarity and explicit rules."""
import re
from dataclasses import asdict, dataclass, field

import yaml

from .config import load_policy
from .data import is_background
from .matching import NAMED_PRODUCT, Match, SemanticIndex, SentenceEmbedder, find_matches
from .registry import INSTALLATION, Registry, stem, words

_POINTS_BACK = re.compile(
    r"\b(?P<noun>(?:those|these|the same|the related|the selected) (?P<what>\w+))"
    r"|\b(?P<bare>them|their|they|it|its|those|these|that (?:with|down|by)|that$|ones"
    r"|the results?|what about|as well|earlier|that summary|what changed)\b", re.I)
_BARE_ENTITY = r"\bthe {}\b(?=\s*(?:[.?!,]|$))"
_AGGREGATE = re.compile(
    r"\b(how many|how much|totals?|counts?|number of|average|sum|trends?|summari[sz]e"
    r"|summary|compare|volumes?|breakdown|themes?|rank|top|highest|most|largest"
    r"|has .* (gone|risen)|did .* (rise|fall|grow))\b", re.I)
_FILTER = re.compile(
    r"\b(in|from|for|during|since|between|with|who|whose|without|unpaid|overdue|active|inactive"
    r"|failed|cancelled|latest|recent|new|linked|about|mentioning|related)\b", re.I)
_DEPENDS = re.compile(r"\b(who|whose|which|those|their|they|its|related|associated|linked|then"
                      r"|relevant|affected|among|where|whether)\b", re.I)
_SIDE_BY_SIDE = re.compile(r"\b(compare|and|versus|vs|alongside)\b", re.I)
_COMPARE = re.compile(r"\bcompare\b|\b(gone|went) (up|down)\b|\b(risen|grown|fallen)\b", re.I)
_COMPARE_SIDES = re.compile(r"\b(with|to|between|and|against|than|versus|vs|by|since)\b", re.I)
_NEXT_CLAUSE = re.compile(r"\b(and|then|but)\b|,", re.I)
_ALL_SOURCES = re.compile(r"\b(every|all) (data ?)?sources?\b|\beverything about\b", re.I)
_IDENTIFIER = re.compile(r"\b(\w+) (?:ids?|numbers?)\b(?! of)", re.I)
_GENERIC = set(
    "show me find list get give can you i we us our the a an my am is are do does did have has any for "
    "of in on to from about by and or with without which what where who when how all only latest "
    "most recent current information data record records results result report database source "
    "sources available permitted access using answer asked earlier team need not sure but "
    "specifying category compare please see it that this".split())


@dataclass
class Plan:
    execution_outcome: str
    retrieval_strategy: str
    execution_mode: str
    selected_datasource_ids: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    candidate_datasource_ids: list = field(default_factory=list)
    clarification_reason: str | None = None
    clarification_question: str | None = None
    page_size: int | None = None     # for the final result, never for an intermediate step
    user_message: str | None = None
    count_check_required: bool = False
    access_limited: bool = False
    evidence: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    metadata_versions: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)


class Router:
    def __init__(self, registry=None, policy=None, embed=None, glossary=None,
                 min_similarity=0.30):
        self.registry = registry or Registry.load()
        self.policy = policy or load_policy()
        self.index = SemanticIndex(self.registry, embed or SentenceEmbedder())
        if glossary is None:
            text = (INSTALLATION / "business_glossary.yaml").read_text(encoding="utf-8")
            glossary = yaml.safe_load(text)
        self.glossary = glossary["undefined_terms"]
        self.versions = {**self.registry.versions, "routing_policy": self.policy.version,
                         "business_glossary": f"{glossary['version']} {glossary['status']}"}
        self.min_similarity = min_similarity

    def route(self, prompt, history=(), *, allowed_sources, page_size=None):
        """Return a retrieval plan.

        `allowed_sources` must come from the trusted policy service. It has no default, so a
        missing permission check fails instead of opening every source.
        """
        if allowed_sources is None or isinstance(allowed_sources, str):
            raise ValueError("allowed_sources must be a collection of source IDs")
        allowed = set(allowed_sources)
        plan = self._route(prompt, list(history), self.registry.subset(allowed))
        usable = {k for k, s in self.registry.sources.items() if s.active}
        if not usable <= allowed:
            full = self._route(prompt, list(history), self.registry.subset(usable))
            wanted = {*full.selected_datasource_ids, *full.candidate_datasource_ids}
            if wanted - allowed:
                plan.access_limited = True
                plan.warnings.append("Part of this request needs data the user cannot access.")
        plan.metadata_versions = dict(self.versions)
        if plan.page_size and page_size:
            plan.page_size = max(1, min(page_size, self.policy.max_page_size))
        return plan

    # Reading the request

    def _context(self, prompt, history, matches):
        """Earlier requests the prompt refers to, or None if it refers to nothing known."""
        requests = [t for t in history if not is_background(t)]
        for ref in _POINTS_BACK.finditer(prompt):
            before = [m for m in matches if m.start < ref.start()]
            named = NAMED_PRODUCT.search(prompt[:ref.start()])
            if ref["noun"]:
                noun = stem(ref["what"])
                inside = (any(stem(m.entity) == noun for m in before)
                          or (named and noun == "product"))
            else:
                inside = bool(before or named)
            if not inside:
                return requests or None
        return requests if requests and not matches else []

    @staticmethod
    def _clarify(reason, question, matches=()):
        return Plan("CLARIFICATION_REQUIRED", "CLARIFICATION_REQUIRED", "NOT_APPLICABLE",
                    candidate_datasource_ids=sorted({m.source_id for m in matches}),
                    clarification_reason=reason, clarification_question=question)

    def _unclear(self, prompt, history, matches, context, registry):
        """Return a clarification plan when the meaning itself is unclear."""
        lowered = " ".join(words(prompt))
        for entry in self.glossary:
            if any(re.search(rf"\b{' '.join(words(t))}\b", lowered) for t in entry["terms"]):
                return self._clarify(entry["reason"], entry["question"], matches)
        if context is None:
            return self._clarify("MISSING_ENTITY",
                                 "Which earlier result or records do you mean?", matches)
        everything = " ".join([prompt, *history])
        for entity in registry.entities():
            noun = entity.name.replace("_", " ").removesuffix("s")
            if re.search(_BARE_ENTITY.format(noun), prompt, re.I) and not (
                    noun == "product" and NAMED_PRODUCT.search(everything)):
                return self._clarify("MISSING_ENTITY", f"Which {noun} do you mean?", matches)
        if not context and _COMPARE.search(prompt) and not _COMPARE_SIDES.search(prompt):
            return self._clarify("MISSING_COMPARISON",
                                 "Which periods, products or regions should be compared?", matches)
        if not (matches or context or NAMED_PRODUCT.search(prompt)) and all(
                w in _GENERIC for w in words(prompt)):
            return self._clarify("AMBIGUOUS_TERM", "What information do you need?")
        return None

    @staticmethod
    def _unknown_identifier(prompt, registry):
        """An identifier the request depends on but no source records, such as a serial number."""
        known = {stem(w) for e in registry.entities()
                 for term in [e.name, *e.fields] for w in words(term)}
        known |= {w for e in registry.entities() for t in e.field_terms for w in t}
        for match in _IDENTIFIER.finditer(prompt):
            word = match[1].lower()
            if word not in _GENERIC and stem(word) not in known:
                return match[0]
        return None

    def _similar(self, text, registry, warnings):
        """Closest source by meaning, used only when no registered term matches."""
        scores = self.index.best(text, registry.sources)
        source_id, (score, entity) = max(scores.items(), key=lambda s: s[1][0])
        if score < self.min_similarity:
            return []
        warnings.append(f"{source_id} was chosen by text similarity only ({score:.2f}).")
        return [Match(source_id, entity, None, text, 0)]

    # Building the plan

    def _route(self, prompt, history, registry):
        if not registry.sources:
            return self._no_match("No source is available to this user.")
        matches = find_matches(prompt, registry)
        context = self._context(prompt, history, matches)
        unclear = self._unclear(prompt, history, matches, context, registry)
        if unclear:
            return unclear
        # Judge against every registered field, so a denied source is not reported as missing data.
        unknown = self._unknown_identifier(prompt, self.registry)
        if unknown:
            return self._no_match(f'No registered source records "{unknown}".')
        if _ALL_SOURCES.search(prompt):
            return self._plan(prompt, list(registry.sources), [], [], registry)

        warnings = []
        turns = [(turn, find_matches(turn, registry) or self._similar(turn, registry, warnings))
                 for turn in context] + [(prompt, matches)]
        if not any(found for _, found in turns):
            turns = [(prompt, self._similar(prompt, registry, warnings))]
        evidence = [m for _, found in turns for m in found]
        if not evidence:
            return self._no_match("No registered source matches this request.")
        selected = list(dict.fromkeys(s for turn in turns for s in self._order(*turn)))

        # Resolve a product name to its ID when a selected source stores only the ID.
        text = " ".join([prompt, *history])
        lookup = False
        if NAMED_PRODUCT.search(text) and not re.search(
                rf"\b{self.registry.id_prefixes['product_id']}-\d+", text):
            owner = next(s for s in self.registry.sources if self._holds(s, "product_name"))
            lacking = [s for s in selected if not self._holds(s, "product_name")]
            by_id = [s for s in lacking if self._holds(s, "product_id")]
            if by_id and owner not in registry.sources:
                return self._clarify("MISSING_ENTITY", "What is the product ID?", evidence)
            if lacking and owner in registry.sources:
                lookup = bool(by_id) or owner not in selected
                if lookup:
                    selected = [owner] + [s for s in selected if s != owner]
        return self._plan(prompt, selected, evidence, warnings, registry, lookup, bool(context))

    def _holds(self, source_id, field_name):
        return any(field_name in e.fields
                   for e in self.registry.sources[source_id].entities.values())

    @staticmethod
    def _no_match(message):
        return Plan("NO_MATCH", "NO_MATCH", "NOT_APPLICABLE", warnings=[message])

    def _plan(self, prompt, selected, evidence, warnings, registry, lookup=False,
              follow_up=False):
        vector = [s for s in selected if registry.sources[s].is_vector]
        if vector:
            strategy = "HYBRID_SQL_VECTOR" if len(vector) < len(selected) else "VECTOR_ONLY"
        else:
            strategy = "SQL_ONLY" if len(selected) == 1 else "MULTI_SOURCE_SQL"
        if len(selected) == 1:
            mode = "SINGLE_SOURCE"
        elif not (lookup or follow_up or _DEPENDS.search(prompt)) and (
                _SIDE_BY_SIDE.search(prompt) or _ALL_SOURCES.search(prompt)):
            mode = "MULTI_SOURCE_PARALLEL"
        else:
            mode = "MULTI_SOURCE_SEQUENTIAL"
        steps = []
        for number, source_id in enumerate(selected, 1):
            source = registry.sources[source_id]
            step = {
                "step_id": f"S{number}", "datasource_id": source_id,
                "operation": "VECTOR_RETRIEVAL" if source.is_vector else "SQL_RETRIEVAL",
                "entities": list(dict.fromkeys(
                    m.entity for m in evidence if m.source_id == source_id)),
                "depends_on": [], "join_path": []}
            if lookup and number == 1:
                step["entities"] = list(dict.fromkeys(["products", *step["entities"]]))
                step["purpose"] = "Find the product ID for the product name"
            if mode == "MULTI_SOURCE_SEQUENTIAL" and steps:
                # Build on the latest linked step, because it already carries the earlier filters.
                linked = [(s["step_id"], path) for s in reversed(steps)
                          if (path := registry.join_path(s["datasource_id"], source_id,
                                                         s["entities"], step["entities"]))]
                if linked:
                    parent, step["join_path"] = linked[0]
                    step["depends_on"] = [parent]
                else:
                    step["depends_on"] = [steps[-1]["step_id"]]
                    warnings.append(f"No registered link to {source_id}.")
                if any("complaints." in link for link in step["join_path"]):
                    warnings.append("Complaint links are unverified. Records without the linked "
                                    "ID will be missing.")
            steps.append(step)
        plan = Plan("READY", strategy, mode, list(selected), steps,
                    evidence=[asdict(m) for m in evidence],
                    warnings=list(dict.fromkeys(warnings)))
        self._set_outcome(plan, prompt, registry)
        return plan

    @staticmethod
    def _order(text, matches):
        """Put sources in running order.

        "Customers whose orders received refunds" names the result first and the narrowest
        condition last, so the first clause is read backwards. Later clauses add to the result.
        """
        split = _NEXT_CLAUSE.search(text)
        end = split.start() if split else len(text)
        first = [m.source_id for m in matches if m.start < end]
        later = [m.source_id for m in matches if m.start >= end]
        return list(dict.fromkeys(list(dict.fromkeys(first))[::-1] + later))

    def _set_outcome(self, plan, prompt, registry):
        """Estimate the outcome. The host must confirm it with a real, authorized count."""
        if _AGGREGATE.search(prompt):
            return
        plan.page_size = self.policy.default_page_size
        plan.count_check_required = True
        filtered = len(plan.steps) > 1 or _FILTER.search(prompt) or NAMED_PRODUCT.search(prompt)
        estimates = []
        for step in plan.steps:
            entities = registry.sources[step["datasource_id"]].entities
            stats = [entities[n].stats for n in step["entities"] or entities]
            estimates += [s.get("approximate_row_count") for s in stats]
            if any(s.get("supports_count_query") is not True for s in stats):
                plan.warnings.append(
                    f"{step['datasource_id']} is not confirmed to support counting.")
        if None in estimates:
            plan.execution_outcome = "READY_WITH_PAGINATION"
            plan.user_message = ("Results are shown one page at a time. The total number of "
                                 "records is not known yet, and more pages may be available.")
            plan.warnings.append("No approximate row count is registered for this data.")
        else:
            estimate = max(estimates)
            if filtered:
                # The registry count is only an upper limit once filters apply.
                estimate = min(estimate, self.policy.max_auto_retrieval_rows)
            plan.execution_outcome = self.policy.outcome(estimate)
        if plan.execution_outcome == "SCOPE_CONFIRMATION_REQUIRED":
            # Registry counts ignore permissions, so the number itself is not shown to the user.
            plan.user_message = ("This request covers a large number of records. Here is a "
                                 "preview. Add a filter, or confirm that you want more.")
