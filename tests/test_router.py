from dataclasses import replace

import numpy as np
import pytest

from idre.config import RetrievalPolicy, load_policy
from idre.registry import Registry
from idre.router import Router

ALL = {"DS001", "DS002", "DS003", "DS004"}


def no_similarity(texts):
    """Stands in for the language model, so these tests cover the rules only."""
    return np.zeros((len(list(texts)), 2))


def registry_with(**rows):
    registry = Registry.load()
    for source in registry.sources.values():
        for name, entity in source.entities.items():
            if name in rows:
                source.entities[name] = replace(entity, stats={
                    "approximate_row_count": rows[name], "supports_count_query": True})
    return registry


@pytest.fixture(scope="module")
def router():
    return Router(embed=no_similarity)


def route(router, prompt, history=(), allowed=ALL):
    return router.route(prompt, history, allowed_sources=allowed)


# Result size

@pytest.mark.parametrize("rows, outcome", [
    (0, "READY"), (30, "READY"), (50, "READY"),
    (51, "READY_WITH_PAGINATION"), (500, "READY_WITH_PAGINATION"),
    (501, "SCOPE_CONFIRMATION_REQUIRED"), (20000, "SCOPE_CONFIRMATION_REQUIRED")])
def test_outcome_thresholds(rows, outcome):
    assert load_policy().outcome(rows) == outcome


def test_settings_can_be_overridden_and_are_checked():
    assert load_policy(overrides={"max_auto_retrieval_rows": 2000}).outcome(1500) == (
        "READY_WITH_PAGINATION")
    with pytest.raises(ValueError):
        RetrievalPolicy(default_page_size=200, max_page_size=100)


def test_page_size_is_capped(router):
    plan = router.route("Show the complaints", allowed_sources=ALL, page_size=5000)
    assert plan.page_size == 100


@pytest.mark.parametrize("prompt, source", [
    ("Show me the customers.", "DS001"), ("Show the complaints.", "DS004"),
    ("Show the refund details.", "DS003"), ("Find unpaid invoices.", "DS003"),
    ("Show customers from Karnataka.", "DS001")])
def test_broad_requests_are_routed_not_questioned(router, prompt, source):
    plan = route(router, prompt)
    assert plan.selected_datasource_ids == [source]
    assert plan.execution_outcome == "READY_WITH_PAGINATION"     # no counts registered yet
    assert plan.page_size == 50
    assert plan.count_check_required
    assert "not known" in plan.user_message


def test_plan_records_the_metadata_versions(router):
    versions = route(router, "Find unpaid invoices.").metadata_versions
    assert set(versions) == {"data_model", "business_terms", "business_glossary",
                             "routing_policy"}
    assert all(versions.values())


def test_large_unfiltered_request_previews_and_asks():
    plan = route(Router(registry_with(customers=20000), embed=no_similarity),
                 "Show me the customers.")
    assert plan.execution_outcome == "SCOPE_CONFIRMATION_REQUIRED"
    assert plan.retrieval_strategy == "SQL_ONLY"
    assert plan.steps and plan.page_size == 50
    assert plan.user_message and "20" not in plan.user_message     # must not reveal the count


def test_small_table_is_ready():
    plan = route(Router(registry_with(refunds=30), embed=no_similarity),
                 "Show the refund details.")
    assert plan.execution_outcome == "READY"
    assert plan.count_check_required


def test_filter_makes_the_registry_count_an_upper_limit():
    plan = route(Router(registry_with(customers=20000), embed=no_similarity),
                 "Show customers from Karnataka.")
    assert plan.execution_outcome == "READY_WITH_PAGINATION"


def test_counting_a_large_table_needs_no_confirmation():
    plan = route(Router(registry_with(customers=20000), embed=no_similarity),
                 "How many customers do we have?")
    assert plan.execution_outcome == "READY"


# Clarification

@pytest.mark.parametrize("prompt, reason", [
    ("Compare sales performance.", "MISSING_COMPARISON"),
    ("Find the best-selling product.", "UNDEFINED_METRIC"),
    ("Show high-value customers.", "UNDEFINED_METRIC"),
    ("Find customers who purchased the product.", "MISSING_ENTITY"),
    ("Show the sales trend for those customers.", "MISSING_ENTITY")])
def test_unclear_requests_are_questioned(router, prompt, reason):
    plan = route(router, prompt, ["I am preparing a report."])
    assert plan.execution_outcome == "CLARIFICATION_REQUIRED"
    assert plan.clarification_reason == reason
    assert plan.clarification_question
    assert plan.selected_datasource_ids == [] and plan.steps == []
    assert plan.candidate_datasource_ids


def test_unregistered_identifier_is_no_match(router):
    plan = route(router, "Show complaints by serial number.")
    assert plan.retrieval_strategy == "NO_MATCH" and not plan.steps


# Plans

def test_product_name_lookup_runs_first(router):
    plan = route(router, "Find complaints about Product B.")
    assert plan.selected_datasource_ids == ["DS002", "DS004"]
    assert plan.execution_mode == "MULTI_SOURCE_SEQUENTIAL"
    assert plan.steps[1]["depends_on"] == ["S1"]
    assert "product_id" in plan.steps[1]["join_path"][0]


def test_complainants_come_from_complaints_not_from_orders(router):
    plan = route(router, "Find customers who complained about Product B.")
    assert plan.selected_datasource_ids == ["DS002", "DS004", "DS001"]
    last = plan.steps[-1]
    assert last["depends_on"] == ["S2"]
    assert last["join_path"] == ["DS004.complaints.customer_id = DS001.customers.customer_id"]


@pytest.mark.parametrize("prompt, order", [
    ("List customers whose orders received refunds.", ["DS003", "DS002", "DS001"]),
    ("Show products associated with complaints and their sales quantities.", ["DS004", "DS002"]),
    ("Find customers with overdue invoices and show their orders.", ["DS003", "DS001", "DS002"])])
def test_narrowest_condition_runs_first(router, prompt, order):
    assert route(router, prompt).selected_datasource_ids == order


def test_link_uses_the_records_that_were_asked_for(router):
    plan = route(router, "Find complaints associated with those orders.",
                 ["Show orders placed in March."])
    assert plan.steps[1]["join_path"] == ["DS002.orders.order_id = DS004.complaints.order_id"]


def test_supplied_product_id_needs_no_lookup(router):
    plan = route(router, "Find complaints about product ID PROD-1002.")
    assert plan.selected_datasource_ids == ["DS004"]
    assert plan.execution_mode == "SINGLE_SOURCE"


def test_independent_sides_run_in_parallel(router):
    plan = route(router, "Show order volumes by month and invoice totals by month.")
    assert plan.retrieval_strategy == "MULTI_SOURCE_SQL"
    assert plan.execution_mode == "MULTI_SOURCE_PARALLEL"
    assert all(not s["depends_on"] for s in plan.steps)


def test_follow_up_uses_the_earlier_request(router):
    history = ["I am reviewing accounts.", "List customers in the north region."]
    plan = route(router, "Which of those customers have unpaid balances?", history)
    assert plan.selected_datasource_ids == ["DS001", "DS003"]
    assert plan.execution_mode == "MULTI_SOURCE_SEQUENTIAL"


def test_background_history_does_not_add_sources(router):
    plan = route(router, "Find unpaid invoices.", ["I want to review product sales."])
    assert plan.selected_datasource_ids == ["DS003"]


# Permissions

def test_permission_decision_is_mandatory(router):
    with pytest.raises(TypeError):
        router.route("Find unpaid invoices.")
    with pytest.raises(ValueError):
        router.route("Find unpaid invoices.", allowed_sources=None)


def test_no_access_means_no_plan(router):
    plan = route(router, "Find unpaid invoices.", allowed=set())
    assert not plan.steps and plan.access_limited


@pytest.mark.parametrize("prompt", [
    "Find unpaid invoices.", "Search every source for Product A.",
    "Show customers with unpaid invoices.", "Find complaints about Product B."])
@pytest.mark.parametrize("denied", sorted(ALL))
def test_denied_source_never_appears(router, prompt, denied):
    plan = route(router, prompt, allowed=ALL - {denied})
    assert denied not in str(plan.to_dict())


def test_partial_access_is_flagged(router):
    plan = route(router, "Show customers with unpaid invoices.", allowed={"DS001"})
    assert plan.selected_datasource_ids == ["DS001"]
    assert plan.access_limited


def test_full_access_is_not_flagged(router):
    assert not route(router, "Show customers with unpaid invoices.").access_limited
    assert not route(router, "Show me the customers.", allowed={"DS001"}).access_limited


def test_inactive_source_is_not_used():
    registry = Registry.load()
    registry.sources["DS003"] = replace(registry.sources["DS003"], active=False)
    plan = route(Router(registry, embed=no_similarity), "Find unpaid invoices.")
    assert "DS003" not in plan.selected_datasource_ids
