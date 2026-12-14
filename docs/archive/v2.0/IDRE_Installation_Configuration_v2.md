# IDRE Installation Configuration v2

**Version:** 2.0  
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

A 70/15/15 train/validation/test split is a starting point only. Split by query family and conversation chain to prevent paraphrase/follow-up leakage. Evaluate on unseen schemas and source configurations. Adding a table normally requires metadata/index refresh and regression tests—not automatic full model retraining.

## Installation checklist
- [ ] Register and health-check all sources.
- [ ] Inspect actual tables, columns and vector payload fields.
- [ ] Compare actual schemas with the companion data model.
- [ ] Validate canonical ID mappings and referential integrity.
- [ ] Measure null rates for complaint customer/order references.
- [ ] Register tenant/user policies in the trusted policy service.
- [ ] Test allowed and denied access cases.
- [ ] Build or refresh metadata embeddings/indexes.
- [ ] Human-review prompt labels and resolve disagreements.
- [ ] Evaluate on unseen sources and security regression cases.

Version the source registry, metadata snapshot, policy bundle and ML models independently.
