# IDRE v2 review and issue log

Date: 2026-12-14. Covers the v2 data model, the v2 prompts and their draft labels.
The v2 source files are unchanged. Agreed label changes are in the v2.2 draft. All other fixes are
proposals.

**Status: the schema is unverified and no v2 label has been checked by a person.**

## Decisions applied on 2026-12-14

| Decision | Result in the v2.1 draft |
|---|---|
| `SQL_ONLY` means exactly one relational source | No label changed. The specification is updated to 1.1. |
| Clarification rows select no sources | 78 rows: sources moved to `candidate_datasource_ids`, with a drafted reason and question |
| Product-name lookup is a step | 14 "Product D" rows changed from parallel to sequential |
| Missing period or scope uses all current data | 10 "Find unpaid invoices" rows changed from clarification to `SQL_ONLY` on DS003 |

Also added: 14 policy test cases in new wording, the settings file `config/routing_policy.json`, and
`scripts/validate_prompts.py`, which checks labels against the definitions.

The handoff message was consolidated later that day and now defines `SQL_ONLY` as "exactly one"
throughout. Earlier versions are in `docs/archive/v2.0/`.

Later the same day, version 2.2 applied two more decisions:

| Decision | Result |
|---|---|
| Broad entity-list requests are routed | 30 rows ("Show me the customers", "Show the complaints", "Show the refund details") changed from clarification to single-source retrieval. This resolves L11. |
| Large results are an execution outcome, not a clarification | Two policy cases now have a route. `RESULT_TOO_LARGE` and `MISSING_SCOPE` are no longer clarification reasons. |

Limits are set in `config/routing_config.yaml`, which replaces `routing_policy.json`. Row-count fields
exist in `datasources.json` but are empty until the real counts are known (L12).

## 1. How to review the labels

The 500 rows contain 91 distinct cases. The other 409 repeat one of them with a suffix such as
"(review case HV-0500)". Review each case once. With the 14 policy test cases, the sheet has 105 rows.

1. Fill in `datasets/review/v2_review_sheet_blind.csv`. It hides the draft labels so that reviewers
   are not influenced by them. Priority 1 is the
   locked test set, priority 2 has known issues, and priority 3 is the rest. Then fill in
   `v1_test_review_sheet_blind.csv`, which holds the 79 v1 test cases.
2. Compare the results with `datasets/review/v2_draft_label_comparison.csv`, which holds both
   drafts, their notes, the known issues and the matching sample IDs.
3. Settle disagreements and record the reason in `reviewer_notes`.

Allowed values:

| Field | Values |
|---|---|
| `selected_datasource_ids` | Any of DS001 to DS004, or empty |
| `retrieval_strategy` | `SQL_ONLY`, `VECTOR_ONLY`, `MULTI_SOURCE_SQL`, `HYBRID_SQL_VECTOR`, `CLARIFICATION_REQUIRED`, `NO_MATCH` |
| `execution_mode` | `SINGLE_SOURCE`, `MULTI_SOURCE_PARALLEL`, `MULTI_SOURCE_SEQUENTIAL`, `NOT_APPLICABLE` |
| `requires_clarification` | true or false |
| `candidate_datasource_ids` | Possible sources, for clarification rows only |
| `clarification_reason` | `MISSING_ENTITY`, `UNDEFINED_METRIC`, `AMBIGUOUS_TERM`, `MISSING_COMPARISON` |
| `clarification_question` | The question to ask the user |
| `answerable_from_schema` | yes, no or partly, judged from the registered data model |
| `expected_outcome` | `READY`, `READY_WITH_PAGINATION`, `SCOPE_CONFIRMATION_REQUIRED`, `CLARIFICATION_REQUIRED`, `NO_MATCH`. Lists of unknown size are `READY_WITH_PAGINATION` |
| `label_version` | Start at 1.0 and increase it if an approved label changes |

Draft A is the label set in `IDRE_Validation_Prompts_500_v2.2_draft.json`. Draft B is
`IDRE_Validation_Prompts_500_v2.validated.json`, found in the Downloads folder. It has the same
prompts, with its labels stored under `llm_validation`.

## 2. Label and prompt issues

Counts describe the original v2 file. L2, L7, L9 and L11 are resolved by the decisions above.

| ID | Issue | Cases / rows | Proposal |
|---|---|---|---|
| L1 | The v2 label fields were described as blank but are all filled in. The file's own schema block is named `llm_validation_schema`. | 91 / 500 | Treat as machine drafts. Rename `human_validation` until a person has reviewed them. |
| L2 | Draft A lists sources on clarification rows; draft B and v1 leave them empty. | 10 / 88 | Leave `selected_datasource_ids` empty and add an optional `candidate_datasource_ids`. |
| L3 | The drafts reach different decisions. See the table below. | 4 / 24 | Reviewer decides. |
| L4 | History contains unfilled `{r}`, `{m}` or `{p}`. | 4 / 40 | Regenerate with real values. As written, they cannot be labelled reliably. |
| L5 | "Show only the overdue ones" follows "the selected customers", who are never identified. | 1 / 10 | Name the customers in the history, or label as clarification. |
| L6 | "Customers whose orders received refunds" selects DS002, but DS003 already links refunds to payments, invoices and `customer_id`. | 1 / 15 | DS001 + DS003, if the actual foreign keys are confirmed. |
| L7 | "Complaint themes for Product D" is labelled parallel, but complaints hold only `product_id`. The name must first be looked up in DS002. | 1 / 14 | Label sequential, or state that name lookup happens before the plan. The Product Z case already includes this lookup. |
| L8 | Complaint counts are requested from DS004, whose registered capabilities are vector search and metadata filter only. | 12 / 14 | Confirm the index can count, and register that capability, or mark as a limitation. |
| L9 | "Find unpaid invoices" is labelled as clarification but may be answerable from `invoice_status`. | 1 / 10 | Decide the rule for requests that have no period or scope. |
| L10 | Low variety: 91 cases come from 41 templates. One prompt appears 35 times and only ever names the North region. | 91 / 500 | Keep one row per case and write new wording. |
| L11 | The missing-scope default applies when data has a well-defined current status. It is unclear whether "Show me the customers", "Show the complaints" and "Show the refund details" qualify. | 3 / 30 | Resolved: they are routed. |
| L13 | "High-value customers" has no agreed definition. v1 labels assume sales data. IDRE now asks the user. | v1 only | Business owner to approve a definition. Until then, label these prompts `CLARIFICATION_REQUIRED`. |
| L12 | `RESULT_TOO_LARGE` cannot be judged yet: the registry holds no approximate row counts and no limit is set. | 2 policy cases | Limits are set. Row counts are still needed. |

Cases where the drafts disagreed before the decisions:

| Prompt | Draft A | Draft B | Suggested starting point |
|---|---|---|---|
| Find customers with product issues | Hybrid, DS004 then DS001 | Clarification | Hybrid, only if complaint `customer_id` is populated |
| Find customers affected by delivery delays | Hybrid, DS004 then DS001 | Clarification | Hybrid, stating that it covers complaints only because no shipment data exists |
| Find customers who complained about Product Z | Hybrid, DS002, DS004, DS001 | No match | Hybrid. The schema supports it, and whether Product Z exists is known only at lookup |
| Show customer lifetime value | Clarification | No match | Clarification. The inputs exist but the definition does not |

Checks that passed for draft A:

- Every `HYBRID_SQL_VECTOR` row uses DS004 and at least one SQL source.
- Every `MULTI_SOURCE_SQL` row uses two or more SQL sources and no vector source.
- No SQL-only case is labelled hybrid, so no correction was needed.
- Repeated copies of a case always carry the same label.

No v1 prompt and history pair matches a v2 pair, so no v1 labels were carried over.

## 3. Definition issues

Both are resolved.

| ID | Issue | Proposal |
|---|---|---|
| D1 | `SQL_ONLY` is defined as "one or more" relational sources, which overlaps with `MULTI_SOURCE_SQL`, "two or more". | Define `SQL_ONLY` as exactly one relational source. Both drafts already follow this. |
| D2 | Section 7.4 of the specification still lists the old labels and has neither `MULTI_SOURCE_SQL` nor `NO_MATCH`. | Update the specification to the v2 definitions as a versioned change. |

## 4. Data model issues

Found by checking the v2 JSON against itself and against `datasources.json`.

| ID | Issue | Proposal |
|---|---|---|
| S1 | All relationships, including complaint links, carry `verified_in_reference_model: true`, although none is verified against production. | Add a separate `verified_in_production` flag, initially false. |
| S2 | `product_id` is `BIGINT` in DS002 and `STRING` in DS004. The model requires a mapping table but does not define one. | Define the mapping table, its owner and its location. |
| S3 | `refunds.order_id` and `support_documents.product_id` have no declared relationship. | Add both, marked optional. |
| S4 | No field declares whether it can be null, though complaint, refund and document links are described as optional. | Add `nullable` to every field. |
| S5 | None of the 14 DS004 fields has business terms. Source matching relies on them. | Add terms such as "issue", "defect" and "troubleshooting". |
| S6 | `tenant_id` is classed `SECURITY` in SQL sources but `INTERNAL` in DS004. | Use `SECURITY` everywhere. |
| S7 | `complaint_text` is classed `INTERNAL` but may contain personal details. | Confirm with the data owner. |
| S8 | `datasources.json` sets `status` only on DS001. | Set it after each source passes a health check. |
| S9 | Relationships have no cardinality, and vector dimensions and similarity metric are missing. | Add them from the actual systems. |
| S10 | `customers` has no registration date, profile-update date, category or phone. About 31 v1 prompts appear to need one of these. | Add the fields if they exist; otherwise relabel those prompts. |

Names, engines, database names, index name and embedding model agree between the two files.

## 5. Checks that need the real systems

These have **not** been run because no DDL, connection or sample data was available.

Please provide:

- `SHOW CREATE TABLE` output for the seven SQL tables.
- Index statistics for `product-complaints`, and a few records with sensitive values removed.
- The product-ID mapping, if one exists.
- The complaint ingestion code or field mapping.

Read-only MySQL checks. Repeat the pattern for each table. The cross-database query works only if
both databases are on the same server; otherwise export the distinct IDs and compare them.

```sql
-- Primary key uniqueness: expect no rows
SELECT order_id, COUNT(*) FROM sales_db.orders GROUP BY order_id HAVING COUNT(*) > 1;

-- Null rate of a link field
SELECT COUNT(*) AS total, SUM(order_id IS NULL) AS missing FROM finance_db.refunds;

-- Links that point nowhere, or to another tenant: expect 0
SELECT COUNT(*) FROM sales_db.orders o
LEFT JOIN customer_db.customers c
  ON c.customer_id = o.customer_id AND c.tenant_id = o.tenant_id
WHERE o.customer_id IS NOT NULL AND c.customer_id IS NULL;
```

| Check | Where | Status |
|---|---|---|
| Tables, columns and types match the model | MySQL DDL | Open |
| Primary keys are unique; foreign keys resolve within the same tenant | MySQL | Open |
| Share of complaints with a verified `customer_id` and `order_id` | Ingestion source, not similarity search | Open |
| Every complaint `product_id` maps to exactly one DS002 product | Mapping table | Open |
| Queries without a tenant filter are rejected | Policy service and retrieval layer | Open |
| A user from tenant A cannot retrieve tenant B's documents | Retrieval layer test | Open |
