# IDRE Installation Configuration v2

**Version:** 2.1 (14 December 2026: added row counts, result limits, business terms, undefined terms
and test-set rules)  
**Purpose:** Installation reference for the four-source IDRE demonstration environment.

## Core principles
- Register databases, vector stores, schemas, metadata and capabilities per application.
- Use business descriptions and synonyms in addition to technical schema names.
- Normalize cross-source identifiers using explicit mappings.
- Resolve permissions from a trusted identity/policy service.
- ML may rank only authorized candidates; downstream retrieval must enforce access again.
- IDRE returns a validated retrieval plan; the host application executes it.

## Data-source catalogue

| ID | Source | Type / engine | Purpose |
|---|---|---|---|
| DS001 | Customer Database | MySQL | Customer profiles, region and account status |
| DS002 | Sales Database | MySQL | Products, orders and order lines |
| DS003 | Finance Database | MySQL | Invoices, payments and refunds |
| DS004 | Product Complaints Knowledge Base | Pinecone vector DB | Complaint narratives and support documents |

Connection details must be stored as secret-manager references, never as passwords or API keys in configuration files.

## Complete entity coverage

| Source | Entity | Key fields |
|---|---|---|
| DS001 | customers | customer_id, full_name, email, region, account_status, tenant_id |
| DS002 | products | product_id, product_name, category, unit_price, tenant_id |
| DS002 | orders | order_id, customer_id, order_date, order_status, tenant_id |
| DS002 | order_items | order_item_id, order_id, product_id, quantity, unit_price, line_amount, tenant_id |
| DS003 | invoices | invoice_id, customer_id, order_id, invoice_date, due_date, invoice_amount, invoice_status, tenant_id |
| DS003 | payments | payment_id, invoice_id, payment_date, payment_amount, payment_status, tenant_id |
| DS003 | refunds | refund_id, payment_id, order_id, refund_date, refund_amount, refund_status, tenant_id |
| DS004 | complaints | complaint_id, customer_id, product_id, order_id, category, complaint_text, resolution, created_date, tenant_id |
| DS004 | support_documents | document_id, product_id, category, content, tenant_id |

The companion `IDRE_Data_Model_and_Relationships.json` contains the machine-readable field definitions, descriptions, data types, sensitivity classifications, relationships and normalization notes.

## Cross-source relationships
- `orders.customer_id` → `customers.customer_id`
- `order_items.order_id` → `orders.order_id`
- `order_items.product_id` → `products.product_id`
- `invoices.customer_id` → `customers.customer_id`
- `invoices.order_id` → `orders.order_id`
- `payments.invoice_id` → `invoices.invoice_id`
- `refunds.payment_id` → `payments.payment_id`
- `complaints.customer_id` → `customers.customer_id` only when verified and populated
- `complaints.product_id` → `products.product_id` after canonical normalization
- `complaints.order_id` → `orders.order_id` only when verified and populated

## Identifier normalization
Use canonical string identifiers in the cross-source metadata contract. Example formats: `CUST-0001`, `PROD-1001`, `ORD-5001`, `INV-7001`, `PAY-8001`, `REF-9001`, `CMP-3001`, `TENANT-001`.

A physical SQL column may be `BIGINT` while vector metadata stores the value as `STRING`. The connector/ingestion layer must apply an explicit mapping and retain the original physical value for traceability. Do not infer identity from product names or silently cast arbitrary identifiers.

## Complaint data limitations
Customer-level complaint questions are answerable only for complaint records with a verified, non-null `customer_id`. Complaint-to-order questions require a verified, non-null `order_id`. General support documents are not necessarily tied to a customer or order. If these references are absent, reviewers should label the prompt as requiring clarification, unavailable data, or a limitation—not assume a join exists.

## Row counts

`datasources.json` holds one `entity_statistics` entry for each table and vector collection:

```json
{
  "datasource_id": "DS003",
  "entity": "refunds",
  "approximate_row_count": null,
  "row_count_last_updated": null,
  "supports_pagination": true,
  "supports_count_query": true
}
```

- The DBA or data owner supplies the counts and the date of each. Leave them `null` until verified, and never enter example figures.
- For vector collections, use the approximate document count. Confirm whether the index supports counting and pagination before setting those two fields.
- Counts are planning hints. The number of matching records also depends on filters and permissions.

| Registry state | IDRE behaviour |
|---|---|
| Count available | Uses it as a first estimate of size |
| Count `null` | Returns the first page, says the total is unknown and allows more pages. Does not ask for clarification |
| Estimate above 500 rows | Returns a preview and asks for a filter or confirmation |

## Result limits

Set in `config/routing_config.yaml`. These are defaults, and each application can override them:

```yaml
retrieval:
  default_page_size: 50
  max_auto_retrieval_rows: 500
  max_page_size: 100
  allow_pagination: true
  large_result_action: ASK_FOR_FILTER
  include_total_count: true
```

| Matching rows | Outcome |
|---|---|
| Up to 50, or a total or summary | `READY` |
| 51 to 500, or unknown | `READY_WITH_PAGINATION` |
| More than 500 | `SCOPE_CONFIRMATION_REQUIRED` |

`CLARIFICATION_REQUIRED` means the request is unclear. It is never used only because a request is broad, has no period or has an unknown size.

The plan's outcome is an estimate. Before returning rows or counts, the host application must:
1. Apply the user's permissions.
2. Get the real count where the source supports it, and apply the same limits.
3. Use limits and pagination on the final result only. Cutting an intermediate step short gives wrong answers.

## Business terms

`config/installation/business_terms.yaml` holds extra words that help match a request to a source. The current terms are proposals, and the data owner must approve them.

| Concept | In use, to be approved | Suggested, not yet in use | Check |
|---|---|---|---|
| Sales | sales, sold, purchased, bought, order history, repeat, returning, units sold | revenue | "Revenue" could mean sales or invoiced amounts |
| Customers | customers, buyers, clients, accounts | | "Account" could also mean a finance account |
| Products | product, item, SKU | merchandise | |
| Complaints | complained, issues, defects, problems, feedback, unhappy, quality issue | faulty, damaged, broken | "Damaged" could describe a delivery |
| Support documents | troubleshooting, guidance, documentation, instructions, product policy | | |
| Finance | invoice, unpaid, overdue, billing, balances, owes, payment, collections | outstanding, due | "Due" is also an ordinary word |
| Refunds | refund | reimbursement, reversal, returned amount | "Returned" could mean goods, which are not recorded |

For each term, the data owner approves its definition, synonyms, source, table or collection, fields, any context-specific meaning, and whether it is safe for routing or needs a question.

A term helps IDRE find a source. It never creates a relationship between records.

## Terms without an agreed definition

`config/installation/business_glossary.yaml` lists words that IDRE must ask about. The current entries are high-value, best, best-selling, problematic, lifetime value, returns and payment problems.

**High-value customer** needs a definition from the business owner. Possible bases are revenue, order frequency, recency, a combined RFM score, or a segment set by the business. The owner must approve the metrics, thresholds, calculation period, and how cancellations and refunds are treated. Until then, IDRE asks the user and offers measurable alternatives.

Definitions are business rules. They must stay configurable and must not be learned by a model.

## Tenant and user permissions
The installation must register application, tenant and user IDs; roles; allowed sources/tables/collections; row-level tenant scope; column-level restrictions; and vector document ACL/filter rules. The sample role policy is illustrative and must be replaced by the host application's trusted policy service.

Example role intent:
- SALES_ANALYST: approved customer fields and sales tables; no finance access by default.
- FINANCE_ANALYST: approved customer/order references and finance tables.
- SUPPORT_AGENT: approved customer/order fields and authorized complaints/support content.
- ADMIN: only explicitly granted access.

Never use an ML prediction to grant access. Filter candidates using trusted policy before ranking, and enforce row/column/document permissions again in SQL and vector retrieval.

## Runtime sequence
1. Receive prompt, history and trusted identity.
2. Resolve context and effective permissions.
3. Retrieve tenant-scoped source/schema metadata.
4. Build semantic and structural features from descriptions, fields, synonyms and relationships.
5. Deterministically exclude unauthorized candidates.
6. Rank eligible sources and predict retrieval strategy/dependencies.
7. Validate and return a retrieval plan.
8. Host retrieval agents execute with data-plane authorization.
9. Aggregate results for the LLM.

## Training and evaluation
Keep human labels, source metadata and access policies logically separate. Human-validated prompts supervise intent, source relevance, strategy, execution dependencies and clarification. Permissions remain deterministic runtime controls, not learned labels.

The test set is locked in `datasets/processed/splits.json`. It holds 96 cases: the 17 priority 1 cases in the v2 review sheet and the 79 v1 test cases. Similar prompts and linked conversations always stay in the same split.

- Do not train or tune on any test case. A case used that way must be replaced before scores are reported.
- People review the labels, and the data owner settles disputes. The model's output is never used as the authority.
- After review, freeze the labels with the reviewer, date, label version and reason.
- Finish the definitions, metadata and label review before training. Do not retrain after isolated changes.
- With each evaluation, record the model, metadata and dataset versions, the scores and the known limitations.

Evaluate on unseen schemas and source configurations. Adding a table normally requires metadata/index refresh and regression tests—not automatic full model retraining.

## Installation checklist
- [ ] Register and health-check all sources.
- [ ] Inspect actual tables, columns and vector payload fields.
- [ ] Compare actual schemas with the companion data model.
- [ ] Validate canonical ID mappings and referential integrity.
- [ ] Measure null rates for complaint customer/order references.
- [ ] Enter verified row counts and their dates for every table and collection.
- [ ] Set page size and result limits for the application.
- [ ] Approve the business terms and record the version.
- [ ] Approve a definition of "high-value customer", or keep it as a question.
- [ ] Register tenant/user policies in the trusted policy service.
- [ ] Test allowed and denied access cases.
- [ ] Build or refresh metadata embeddings/indexes.
- [ ] Human-review the 96 test cases first, resolve disagreements and freeze the labels.
- [ ] Human-review the remaining prompt labels.
- [ ] Evaluate on unseen sources and security regression cases.

Version the source registry, metadata snapshot, policy bundle and ML models independently. Each routing plan lists the data model, business terms, glossary and routing policy versions it used in `metadata_versions`.
