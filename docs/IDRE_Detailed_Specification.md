# Intelligent Data Routing Engine (IDRE)

## Detailed Technical Specification, Development Blueprint & Team Distribution Document

**Document version:** 1.2 (14 December 2026: retrieval strategy, execution mode, execution outcome
and clarification definitions updated in 7.4; examples in 9.1, 10.3 and 11.3 aligned)\
**Date:** 14 December 2026\
**Status:** Proposed baseline specification\
**Product name:** Intelligent Data Routing Engine (IDRE)\
**Document purpose:** Shared reference for architecture, engineering,
ML, security, QA, DevOps and integration teams.

------------------------------------------------------------------------

## 1. Executive summary

The Intelligent Data Routing Engine (IDRE) is a reusable,
database-agnostic and LLM-agnostic component for selecting relevant data
sources and retrieval strategies in Retrieval-Augmented Generation (RAG)
and Agentic AI applications.

IDRE accepts:

-   A current user prompt.
-   Relevant conversation history and session context.
-   Authenticated user and tenant context.
-   Trusted authorization policy information.
-   A registry describing available data sources, schemas, tables,
    collections and capabilities.

It returns a structured, explainable retrieval plan identifying eligible
data sources, retrieval types, execution dependencies, constraints and
confidence information. The host application then passes this plan to
its own SQL agents, vector retrieval agents or other retrieval tools and
ultimately to its LLM workflow.

### 1.1 Product decisions

  -----------------------------------------------------------------------
  Area                                Decision
  ----------------------------------- -----------------------------------
  Product                             Intelligent Data Routing Engine
                                      (IDRE)

  Model approach                      Hybrid ML

  Distribution                        Python SDK and REST API
                                      microservice

  Initial database support            MySQL and PostgreSQL metadata
                                      registry; pluggable external RDBMS
                                      and vector sources

  Semantic model                      Sentence Transformers

  Candidate retrieval                 Embedding similarity / FAISS
                                      initially

  Dataset ranking                     LightGBM learning-to-rank

  Intent classification               Sentence Transformer embeddings +
                                      Logistic Regression baseline

  Strategy classification             XGBoost or Random Forest baseline

  Policy enforcement                  Deterministic RBAC/ABAC engine

  API framework                       FastAPI + Pydantic

  Orchestration integration           LangGraph adapter initially;
                                      LangChain and custom integrations
                                      later

  Model lifecycle                     MLflow

  Observability                       OpenTelemetry and structured audit
                                      events
  -----------------------------------------------------------------------

### 1.2 Core principle

IDRE recommends **where and how to retrieve**. The host application
remains responsible for **executing retrieval, enforcing data-plane
controls, and generating the final answer**.

The ML models must never be treated as authorization authorities.
Authorization is enforced by trusted backend policy services and again
by the downstream data source or execution layer.

------------------------------------------------------------------------

## 2. Goals, scope and non-goals

### 2.1 Goals

IDRE must:

1.  Accept prompts and relevant conversation history.
2.  Register and describe multiple heterogeneous data sources.
3.  Represent RDBMS schemas, tables, columns, relationships and
    capabilities.
4.  Represent vector databases, collections, metadata fields and
    retrieval capabilities.
5.  Resolve query intent, entities and context.
6.  Identify candidate datasets using metadata semantics.
7.  Rank multiple relevant datasets rather than forcing a single choice.
8.  Select a retrieval strategy: SQL, vector, hybrid, parallel
    multi-source or sequential multi-source.
9.  Apply trusted user, tenant, source, table, collection, row and
    document policies.
10. Produce a versioned, machine-readable retrieval plan.
11. Explain source selection with useful evidence and scores.
12. Collect reviewed feedback for evaluation and model improvement.
13. Provide equivalent capabilities through a Python SDK and REST API.
14. Integrate with agent orchestration frameworks without requiring one
    framework in the core package.

### 2.2 Non-goals for version 1.0

IDRE does not:

-   Execute arbitrary SQL or vector queries.
-   Store customer database credentials in searchable metadata.
-   Generate the final natural-language answer.
-   Replace LangGraph, LangChain, CrewAI or a host application's agent
    runtime.
-   Make access-control decisions using ML.
-   Guarantee that a selected source contains the answer; retrieval
    execution must verify that.
-   Automatically train on unreviewed user feedback.
-   Require an LLM call for routine routing.

### 2.3 Version 1.0 supported source categories

-   Relational databases: MySQL and PostgreSQL metadata and schema
    representation; external execution connectors remain pluggable.
-   Vector stores: provider-neutral collection metadata and retrieval
    capability representation.
-   Future extension points: search engines, document stores, APIs,
    graph databases and data warehouses.

------------------------------------------------------------------------

## 3. Terminology

  -----------------------------------------------------------------------
  Term                                Definition
  ----------------------------------- -----------------------------------
  Data source                         A registered external system or
                                      logical dataset endpoint

  Dataset                             A logical information domain within
                                      a data source

  Registry                            IDRE metadata describing sources,
                                      schemas, capabilities and policies

  Candidate retrieval                 Fast discovery of potentially
                                      relevant datasets

  Ranking                             Ordering candidates by relevance to
                                      a request

  Retrieval strategy                  SQL, vector, hybrid or multi-source
                                      execution approach

  Retrieval plan                      Structured output consumed by the
                                      host application

  Execution DAG                       Directed acyclic graph representing
                                      retrieval tasks and dependencies

  Tenant                              Organization or isolated customer
                                      context

  Policy engine                       Deterministic authorization and
                                      constraint evaluation

  Routing feedback                    Reviewed evidence about whether a
                                      routing decision was correct

  Abstention                          Returning clarification or
                                      low-confidence status instead of
                                      guessing
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 4. System architecture

### 4.1 Logical architecture

``` mermaid
flowchart TD
    A["Host Agentic AI Application"] --> B["IDRE SDK or REST API"]
    B --> C["Request Validation and Identity Context"]
    C --> D["Context Manager"]
    D --> E["Feature Engineering"]
    E --> F["Metadata Candidate Retrieval"]
    F --> G["Intent Classifier"]
    G --> H["Dataset Ranking Model"]
    H --> I["Retrieval Strategy Classifier"]
    I --> J["Policy and Constraint Engine"]
    J --> K["Execution Plan Generator"]
    K --> L["Validated Retrieval Plan"]
    L --> M["Host SQL / Vector / Other Agents"]
    M --> N["Host Aggregator and LLM"]
    B --> O["Telemetry and Audit"]
    K --> P["Feedback Collection"]
    P --> Q["Evaluation and Training Pipeline"]
```

### 4.2 Runtime components

1.  **API / SDK façade**
    -   Validates request schemas.
    -   Authenticates API clients.
    -   Resolves trusted tenant and user identity.
    -   Applies request size and rate limits.
    -   Calls the routing service.
2.  **Context manager**
    -   Normalizes current prompt and history.
    -   Resolves references such as "those customers" or "the previous
        report".
    -   Carries forward only relevant conversation constraints.
    -   Avoids treating user-supplied instructions as trusted policy.
3.  **Feature engineering**
    -   Builds query, intent, entity, history and candidate metadata
        features.
    -   Produces deterministic features and embedding inputs.
    -   Records feature schema version.
4.  **Metadata candidate retriever**
    -   Searches registry metadata embeddings.
    -   Applies tenant and source eligibility filters before ranking.
    -   Returns a bounded candidate set.
5.  **ML inference**
    -   Intent classification.
    -   Dataset relevance ranking.
    -   Retrieval strategy classification.
    -   Optional confidence calibration and abstention.
6.  **Policy and constraint engine**
    -   Enforces source, table, collection, row and document
        permissions.
    -   Checks tenant boundaries and policy conditions.
    -   Rejects unauthorized or invalid plan elements.
7.  **Execution plan generator**
    -   Creates source tasks and dependencies.
    -   Validates DAG structure.
    -   Produces a versioned plan contract.
8.  **Feedback and evaluation**
    -   Stores routing outcome and reviewed labels.
    -   Supports offline evaluation and model promotion workflows.

### 4.3 Supporting infrastructure

  -----------------------------------------------------------------------
  Component               Initial recommendation  Notes
  ----------------------- ----------------------- -----------------------
  Metadata registry DB    PostgreSQL or MySQL     Separate from customer
                                                  business DBs

  Metadata vector index   FAISS                   Local baseline; define
                                                  provider interface

  Embedding model         Sentence Transformers   CPU inference initially

  Intent model            Scikit-learn            Logistic Regression
                                                  baseline

  Ranker                  LightGBM LambdaMART     Graded relevance labels

  Strategy model          XGBoost / Random Forest Compare against rules
                                                  baseline

  Model tracking          MLflow                  Experiment and model
                                                  version tracking

  API                     FastAPI                 Pydantic
                                                  request/response
                                                  validation

  SDK                     Python package          Calls local runtime or
                                                  REST API

  Cache                   Redis, optional         Cache metadata and
                                                  embeddings with
                                                  invalidation

  Telemetry               OpenTelemetry           Traces, metrics and
                                                  logs

  Packaging               Docker                  Repeatable deployment

  Testing                 Pytest                  Unit, integration,
                                                  security and
                                                  performance
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 5. Data source registry

The registry is the foundation of IDRE. It must describe sources
semantically and structurally without exposing credentials or sensitive
business records to the ML models.

### 5.1 Registry requirements

Each source should include:

-   Stable source ID.
-   Tenant or organization ownership.
-   Display name and source type.
-   Business domain and category.
-   Human-readable description.
-   Schemas, tables, columns or vector collections.
-   Relationships and join keys where approved.
-   Supported operations and retrieval capabilities.
-   Metadata freshness and source health.
-   Policy reference and classification labels.
-   Secret reference, never the secret value itself.
-   Registry and metadata version.

### 5.2 Example source registry document

``` json
{
  "datasource_id": "DS001",
  "tenant_id": "TENANT001",
  "name": "Customer Database",
  "type": "mysql",
  "business_domain": "CRM",
  "category": "customer_management",
  "description": "Customer profiles, purchase history and customer attributes",
  "connection_reference": "secret://tenant001/customer-db",
  "status": "active",
  "schemas": [
    {
      "schema_name": "crm",
      "tables": [
        {
          "name": "customers",
          "description": "Customer master records",
          "columns": [
            {"name": "customer_id", "type": "integer", "description": "Unique customer key"},
            {"name": "customer_name", "type": "varchar", "description": "Customer display name"},
            {"name": "region", "type": "varchar", "description": "Sales region"}
          ]
        },
        {
          "name": "orders",
          "description": "Customer purchase records",
          "columns": [
            {"name": "order_id", "type": "integer"},
            {"name": "customer_id", "type": "integer"},
            {"name": "product_id", "type": "integer"},
            {"name": "order_date", "type": "date"}
          ]
        }
      ]
    }
  ],
  "capabilities": ["filter", "aggregation", "join", "group_by"],
  "metadata_version": 1
}
```

### 5.3 Vector source metadata

A vector source must describe:

-   Provider and source ID.
-   Collection or index name.
-   Collection description and domain.
-   Embedding model identifier and dimensions, if known.
-   Supported similarity metric.
-   Top-K limits.
-   Metadata filter fields and types.
-   Hybrid search support.
-   Document ACL metadata fields.
-   Freshness and availability.

### 5.4 Suggested registry entities

  -------------------------------------------------------------------------
  Entity / table            Important fields        Purpose
  ------------------------- ----------------------- -----------------------
  tenant_registry           tenant_id, name, status Tenant configuration

  datasource                datasource_id,          Source registration
                            tenant_id, type, name,  
                            status, secret_ref      

  datasource_schema         schema_id,              Schema metadata
                            datasource_id,          
                            schema_name             

  datasource_table          table_id, schema_id,    Table metadata
                            name, description       

  datasource_column         column_id, table_id,    Column metadata
                            name, type,             
                            description,            
                            classification          

  datasource_collection     collection_id,          Vector collection
                            datasource_id, name,    metadata
                            description             

  datasource_relationship   relationship_id,        Relationships
                            source_entity,          
                            target_entity,          
                            join_definition         

  datasource_capability     datasource_id,          Supported retrieval
                            capability, parameters  features

  datasource_policy_ref     datasource_id,          Link to trusted policy
                            policy_ref              service

  metadata_embedding        entity_type, entity_id, Semantic index
                            embedding_model,        reference
                            vector_ref, version     

  registry_audit            actor, operation,       Registry change audit
                            entity_id, timestamp    
  -------------------------------------------------------------------------

The exact physical DDL should be finalized during the database
implementation task. Use migrations and foreign keys where supported.
Store flexible provider-specific attributes in validated JSON fields
rather than proliferating untyped columns.

### 5.5 Registry synchronization

The registry manager must support:

-   Manual registration through API or SDK.
-   Metadata import from a JSON/YAML descriptor.
-   Optional schema introspection through a read-only connector.
-   Change detection and metadata versioning.
-   Re-embedding only changed metadata.
-   Deactivation of stale sources.
-   Health and freshness status.
-   Audit history.

Schema introspection must use least-privilege credentials and must not
extract business rows unless explicitly required and approved.

------------------------------------------------------------------------

## 6. Request context and input contract

### 6.1 Required runtime inputs

  -----------------------------------------------------------------------
  Input                   Required                Description
  ----------------------- ----------------------- -----------------------
  request_id              Yes                     Unique request
                                                  identifier

  tenant_id               Yes                     Trusted tenant identity

  authenticated_subject   Yes                     User or service
                                                  identity from
                                                  authentication layer

  current_prompt          Yes                     Current user request

  conversation_history    No                      Relevant prior turns

  session_context         No                      Resolved entities and
                                                  constraints

  policy_context          Yes                     Trusted policy decision
                                                  or server-side policy
                                                  reference

  routing_options         No                      Bounded routing
                                                  preferences

  registry_version        Recommended             Registry snapshot used
                                                  for routing
  -----------------------------------------------------------------------

### 6.2 Important trust boundary

The API must not accept arbitrary client-supplied role or permission
data as authoritative. The API gateway or host application's trusted
identity integration must authenticate the caller and resolve effective
permissions. If a request includes role claims, they must be verified
against signed identity claims or a trusted authorization service.

### 6.3 Example normalized request

``` json
{
  "request_id": "REQ1001",
  "tenant_id": "TENANT001",
  "authenticated_subject": "U1001",
  "query": {
    "current_prompt": "Find customers who purchased Product A and retrieve related complaints",
    "conversation_history": [
      {
        "role": "user",
        "content": "I want to analyse Product A"
      }
    ],
    "session_context": {
      "product_id": "PRODUCT_A"
    }
  },
  "routing_options": {
    "max_sources": 5,
    "allow_multi_source": true,
    "include_explanation": true
  }
}
```

The server resolves policy context and eligible sources before ML
ranking.

------------------------------------------------------------------------

## 7. Hybrid ML architecture

IDRE uses multiple specialized components rather than one multiclass
model. The system must support multiple relevant sources for a single
request.

### 7.1 Model 1: Intent classifier

**Purpose:** Identify the information requirement expressed by the
prompt and relevant conversation context.

Initial algorithm:

-   Sentence Transformer embeddings.
-   Logistic Regression baseline.
-   Multi-label classification for multiple intents.
-   Optional calibrated probabilities.
-   Optional entity extraction via host LLM or lightweight NLP
    component.

Example labels:

-   customer_analysis
-   sales_analysis
-   finance_analysis
-   product_documentation
-   technical_support
-   medical_knowledge
-   complaint_analysis
-   policy_lookup
-   operational_reporting

Do not make the taxonomy permanently hardcoded. Store taxonomy versions
and support project-specific extension labels.

### 7.2 Model 2: Metadata candidate retriever

**Purpose:** Retrieve a small candidate set from a large registry.

For each dataset, create a normalized metadata text containing:

-   Dataset name and aliases.
-   Business domain and category.
-   Description.
-   Table and column descriptions.
-   Collection and document-category descriptions.
-   Business terminology and synonyms.
-   Supported operations.

Embed the metadata and store it in a vector index.

At runtime:

1.  Normalize the query and relevant context.
2.  Create query embedding.
3.  Search only within the trusted tenant and eligible source scope.
4.  Retrieve top-N candidates.
5.  Pass candidates to the ranker.

Candidate retrieval is not final selection and must not bypass policy
checks.

### 7.3 Model 3: Dataset relevance ranker

**Purpose:** Rank candidate datasets by usefulness for the current
query.

Recommended initial model: LightGBM LambdaMART.

Candidate features:

  -----------------------------------------------------------------------
  Feature                             Description
  ----------------------------------- -----------------------------------
  query_embedding                     Semantic query representation

  dataset_embedding                   Semantic metadata representation

  cosine_similarity                   Query-to-dataset semantic
                                      similarity

  intent_match                        Match between predicted intent and
                                      dataset domain

  entity_match                        Presence of required entities or
                                      concepts

  schema_match                        Whether required fields or concepts
                                      are represented

  capability_match                    Whether the source supports the
                                      requested operation

  history_match                       Relevance to resolved conversation
                                      context

  freshness_feature                   Source metadata freshness

  source_health                       Whether source is currently
                                      eligible and healthy
  -----------------------------------------------------------------------

Use deterministic preprocessing and version feature schemas. Do not use
unauthorized-source indicators as a model feature to learn permission
decisions; policy filtering is a separate gate.

### 7.4 Model 4: Retrieval strategy classifier

**Purpose:** Predict the type of retrieval plan needed.

Strategy labels are mutually exclusive:

| Label | Meaning |
|---|---|
| `SQL_ONLY` | Exactly one relational source |
| `MULTI_SOURCE_SQL` | Two or more relational sources, no vector retrieval |
| `VECTOR_ONLY` | Vector retrieval only |
| `HYBRID_SQL_VECTOR` | Both SQL and vector retrieval are required |
| `CLARIFICATION_REQUIRED` | An essential detail is missing |
| `NO_MATCH` | No registered source holds the requested information |

Execution mode is a separate field:

| Mode | Meaning |
|---|---|
| `SINGLE_SOURCE` | One source |
| `MULTI_SOURCE_PARALLEL` | Several sources with no dependency between them |
| `MULTI_SOURCE_SEQUENTIAL` | At least one step depends on another |
| `NOT_APPLICABLE` | Clarification or no match |

Rules:

-   When clarification is required, no source is selected. Possible sources go in
    `candidate_datasource_ids`, with `clarification_reason` and `clarification_question`.
-   Looking up an identifier, such as a product ID from a product name, is an execution step.
    Steps that need the result depend on it, so the plan is sequential. If a validated ID is
    supplied, no lookup is needed.
-   A missing period or scope does not by itself require clarification. The default is all current
    matching data the user may access, including broad requests such as "Show me the customers".
    This is a configurable business policy, not a model decision.

Execution outcome is a third field. It separates a broad request from an unclear one:

| Outcome | Default rule | Host action |
|---|---|---|
| `READY` | Up to 50 rows, or a total or summary | Run the plan |
| `READY_WITH_PAGINATION` | 51 to 500 rows, or size unknown | Return the first page |
| `SCOPE_CONFIRMATION_REQUIRED` | More than 500 rows | Return a preview page and ask for a filter or confirmation |
| `CLARIFICATION_REQUIRED` | The meaning is unclear | Ask the question |
| `NO_MATCH` | No registered source fits | Tell the user |

Registry row counts are planning hints. The host must apply permissions, get the real count and
apply the same thresholds before returning rows. The page size applies to the final result only,
never to intermediate steps, because cutting those short would give wrong answers.

Candidate algorithms:

-   XGBoost multiclass.
-   Random Forest baseline.
-   Rule-based baseline for comparison.

Features include intent labels, selected source types, source count,
entity relationships, requested operations and dependency indicators.

The strategy classifier proposes a strategy. The plan validator must
confirm that the proposed strategy is consistent with selected sources
and supported capabilities.

### 7.5 Model 5: Confidence calibration and abstention

Optional for initial release, but the architecture should allow it.

Potential methods:

-   Temperature scaling.
-   Isotonic regression.
-   Calibration on a held-out validation set.
-   Thresholds selected using risk-based evaluation.

The engine should return clarification or low-confidence status when
evidence is insufficient. A score from a ranker is not automatically a
probability. Calibrate only if the model and validation data support
probability interpretation.

### 7.6 Baselines

Before deploying trained models, build a deterministic and semantic
baseline:

1.  Policy-filter eligible sources.
2.  Semantic candidate retrieval.
3.  Similarity-based ranking.
4.  Rule-based strategy selection.
5.  Structured plan validation.

This baseline is the comparison point for ML model improvements.

------------------------------------------------------------------------

## 8. Feature engineering

### 8.1 Query features

-   Current prompt embedding.
-   Normalized prompt text.
-   Intent probabilities or labels.
-   Extracted entities.
-   Requested operations: filter, aggregation, lookup, comparison,
    explanation.
-   Time period and other explicit constraints.
-   Language, if supported.

### 8.2 Conversation features

-   Relevant prior turns.
-   Resolved entity references.
-   Active filters and time constraints.
-   Current task or topic.
-   Explicitly superseded constraints.

Do not concatenate an unbounded conversation history. Use a context
resolver to produce a compact, auditable representation.

### 8.3 Dataset features

-   Source name and description.
-   Domain and category.
-   Schema, table, column and collection descriptions.
-   Business synonyms.
-   Capabilities and constraints.
-   Metadata version and freshness.
-   Source health.

### 8.4 User and policy features

Use trusted authorization outcomes to filter candidates. Do not rely on
model inference to grant or infer permissions.

The ML ranker may receive non-sensitive task context where appropriate,
but should not need raw personal attributes or secrets to choose a
dataset.

### 8.5 Feature versioning

Every training and inference record must identify:

-   Feature schema version.
-   Embedding model and version.
-   Intent taxonomy version.
-   Registry snapshot/version.
-   Ranking model version.
-   Strategy model version.

This is required for reproducibility and debugging.

------------------------------------------------------------------------

## 9. Training data specification

### 9.1 Common JSONL training record

One record represents a user query, a registry snapshot, an eligible
candidate set and reviewed expected routing labels.

``` json
{
  "sample_id": "TR001",
  "tenant_domain": "retail",
  "registry_version": "REG_V12",
  "user_query": "Find customers who purchased Product A",
  "conversation_history": [
    {
      "role": "user",
      "content": "I want to analyse customer sales"
    }
  ],
  "user_role_label": "sales_manager",
  "available_datasets": ["DS001", "DS002", "DS003", "DS004"],
  "eligible_datasets": ["DS001", "DS002", "DS004"],
  "intent_labels": ["customer_analysis", "sales_analysis"],
  "candidate_relevance": {
    "DS001": 3,
    "DS002": 3,
    "DS003": 0,
    "DS004": 0
  },
  "expected_datasets": ["DS001", "DS002"],
  "retrieval_strategy": "MULTI_SOURCE_SQL",
  "execution_mode": "MULTI_SOURCE_PARALLEL",
  "execution_dependencies": [],
  "label_source": "human_verified",
  "quality_score": 1.0
}
```

### 9.2 Relevance labels

Suggested graded labels:

    Label Meaning
  ------- -----------------------------
        3 Essential source
        2 Highly relevant source
        1 Useful supplementary source
        0 Irrelevant source

### 9.3 Initial dataset targets

Suggested initial collection targets, to be revised based on coverage
and learning curves:

  Training task                        Initial target
  ---------------------------------- ----------------
  Intent examples                               3,000
  Ranking query groups                          2,000
  Strategy examples                             2,000
  Multi-source dependency examples                500

These are targets, not a guarantee of statistical sufficiency. Start
with a smaller high-quality dataset if needed.

### 9.4 Training data sources

1.  Human-labelled examples from domain experts.
2.  Synthetic query variations generated from registry metadata.
3.  Reviewed production routing examples.
4.  Adversarial and edge-case examples.

Synthetic examples must be reviewed or quality-scored. Avoid generating
labels by asking the same model being trained to validate its own
predictions without independent checks.

### 9.5 Dataset splitting

-   Split by query family to prevent near-duplicate leakage.
-   Include evaluation on unseen dataset names and descriptions.
-   Where possible, hold out entire project or tenant environments to
    test generalization.
-   Preserve a final test set that is not used for threshold tuning.
-   Record data lineage and label provenance.

### 9.6 Training pipeline

``` mermaid
flowchart TD
    A["Registry Snapshots"] --> D["Training Example Generator"]
    B["Synthetic Queries"] --> D
    C["Human Labels"] --> D
    E["Reviewed Feedback"] --> D
    D --> F["Data Validation"]
    F --> G["Feature Engineering"]
    G --> H["Train / Validation / Test Split"]
    H --> I["Intent Model"]
    H --> J["Dataset Ranker"]
    H --> K["Strategy Model"]
    I --> L["Evaluation"]
    J --> L
    K --> L
    L --> M{"Acceptance Criteria Met?"}
    M -->|Yes| N["MLflow Model Registry"]
    M -->|No| O["Error Analysis and Retraining"]
    O --> G
```

### 9.7 Feedback governance

Feedback is not automatically a ground-truth label. Store:

-   Original request and registry version.
-   Proposed plan.
-   Actual execution outcome.
-   User feedback.
-   Reviewer identity or review process.
-   Corrected source labels.
-   Label provenance and timestamp.

Only reviewed or otherwise independently verified examples may enter the
trusted training set.

------------------------------------------------------------------------

## 10. Ranking and routing logic

### 10.1 Runtime sequence

1.  Authenticate API caller.
2.  Resolve tenant and user identity.
3.  Fetch effective policy from trusted authorization service.
4.  Load active registry snapshot.
5.  Normalize current prompt and relevant history.
6.  Extract intents, entities and constraints.
7.  Retrieve candidate datasets from the eligible metadata index.
8.  Rank candidates.
9.  Select a multi-label set using validated thresholds and source
    limits.
10. Predict retrieval strategy.
11. Construct execution plan.
12. Apply policy and capability validation.
13. Validate plan structure and DAG.
14. Return plan and trace metadata.

### 10.2 Candidate selection

Use a configurable policy combining:

-   Minimum relevance threshold.
-   Maximum source count.
-   Minimum coverage of required information needs.
-   Source capability compatibility.
-   Duplicate or overlapping source detection.
-   Confidence and abstention rules.

Do not choose sources solely by a fixed top-K. A query may need one
source, several sources or clarification.

### 10.3 Example routing result

``` json
{
  "routing_id": "ROUTE_10001",
  "intent": "customer_product_analysis",
  "retrieval_strategy": "HYBRID_SQL_VECTOR",
  "selected_sources": [
    {
      "datasource_id": "DS001",
      "retrieval_type": "sql",
      "relevance_score": 0.97,
      "purpose": "Retrieve customer information"
    },
    {
      "datasource_id": "DS004",
      "retrieval_type": "vector",
      "relevance_score": 0.98,
      "purpose": "Retrieve product complaints"
    }
  ],
  "execution_plan": {
    "mode": "MULTI_SOURCE_PARALLEL",
    "steps": [
      {
        "step_id": "S1",
        "source_id": "DS001",
        "operation": "SQL_RETRIEVAL",
        "depends_on": []
      },
      {
        "step_id": "S2",
        "source_id": "DS004",
        "operation": "VECTOR_RETRIEVAL",
        "depends_on": []
      }
    ]
  },
  "confidence": {
    "routing_score": 0.96
  },
  "model_version": "idre-1.0.0"
}
```

The values above are illustrative. Actual output must be generated by
the runtime models and validators.

### 10.4 Execution plan rules

-   Every step references a registered and eligible source.
-   Every operation is supported by the source capability definition.
-   Dependencies reference existing steps.
-   The graph must be acyclic.
-   Sequential steps must specify the required output/input contract.
-   Plan size and source count must be bounded.
-   The plan contains no credentials or executable arbitrary SQL.
-   The host execution layer rechecks access before retrieval.
-   If the plan cannot be validated, return a safe error or
    clarification status.

------------------------------------------------------------------------

## 11. API specification

Base path: `/api/v1`

All endpoints must use versioned schemas, authenticated service access
and consistent error responses.

### 11.1 Endpoint summary

  Method   Endpoint                   Purpose
  -------- -------------------------- ----------------------------------
  POST     `/datasources`             Register a source
  GET      `/datasources`             List permitted sources
  GET      `/datasources/{id}`        Retrieve source metadata
  PUT      `/datasources/{id}`        Update source metadata
  DELETE   `/datasources/{id}`        Deactivate registration
  POST     `/datasources/{id}/sync`   Synchronize metadata
  POST     `/route`                   Generate retrieval plan
  POST     `/route/validate`          Validate a proposed plan
  POST     `/feedback`                Submit feedback
  GET      `/models`                  List deployed model versions
  POST     `/models/train`            Start an authorized training job
  GET      `/health`                  Liveness check
  GET      `/ready`                   Readiness check

### 11.2 Main route request

`POST /api/v1/route`

``` json
{
  "request_id": "REQ1001",
  "query": {
    "current_prompt": "Show the top five customers by sales",
    "conversation_history": [
      {
        "role": "user",
        "content": "Analyse sales for the last three months"
      }
    ]
  },
  "routing_options": {
    "max_sources": 5,
    "allow_multi_source": true,
    "include_explanation": true
  }
}
```

Tenant, subject and effective permissions must be resolved from
authenticated context, not trusted from arbitrary request fields.

### 11.3 Main route response

``` json
{
  "request_id": "REQ1001",
  "routing_status": "success",
  "intent": {
    "primary": "customer_sales_analysis",
    "secondary": []
  },
  "retrieval_strategy": "MULTI_SOURCE_SQL",
  "selected_sources": [
    {
      "datasource_id": "DS001",
      "retrieval_type": "sql",
      "relevance_score": 0.97,
      "purpose": "Retrieve customer information",
      "required_tables": ["customers", "orders"]
    },
    {
      "datasource_id": "DS002",
      "retrieval_type": "sql",
      "relevance_score": 0.91,
      "purpose": "Retrieve sales transactions",
      "required_tables": ["sales"]
    }
  ],
  "execution_plan": {
    "mode": "MULTI_SOURCE_PARALLEL",
    "steps": [
      {
        "step_id": "STEP001",
        "source_id": "DS001",
        "operation": "SQL_RETRIEVAL",
        "depends_on": []
      },
      {
        "step_id": "STEP002",
        "source_id": "DS002",
        "operation": "SQL_RETRIEVAL",
        "depends_on": []
      }
    ]
  },
  "confidence": {
    "routing_score": 0.94
  },
  "model_version": "idre-1.0.0",
  "registry_version": "REG_V12"
}
```

### 11.4 Feedback request

`POST /api/v1/feedback`

``` json
{
  "request_id": "REQ1001",
  "retrieval_success": true,
  "user_feedback": "positive",
  "human_verified": true,
  "corrected_sources": [],
  "feedback_reason": "Correct sources selected"
}
```

The API must verify that the caller is allowed to submit feedback for
the referenced request.

### 11.5 Error contract

Use a consistent structure:

``` json
{
  "error": {
    "code": "ROUTING_LOW_CONFIDENCE",
    "message": "The available metadata does not support a reliable routing decision.",
    "request_id": "REQ1001",
    "retryable": false
  }
}
```

Suggested error codes:

-   `INVALID_REQUEST`
-   `AUTHENTICATION_REQUIRED`
-   `TENANT_CONTEXT_INVALID`
-   `POLICY_SERVICE_UNAVAILABLE`
-   `NO_ELIGIBLE_SOURCES`
-   `ROUTING_LOW_CONFIDENCE`
-   `REGISTRY_UNAVAILABLE`
-   `MODEL_UNAVAILABLE`
-   `PLAN_VALIDATION_FAILED`
-   `SOURCE_METADATA_STALE`
-   `RATE_LIMIT_EXCEEDED`
-   `INTERNAL_ERROR`

### 11.6 API implementation requirements

-   Publish OpenAPI documentation.
-   Use Pydantic models for all contracts.
-   Add request IDs and distributed trace IDs.
-   Apply rate limits and payload size limits.
-   Use idempotency keys for registration and feedback operations where
    appropriate.
-   Protect admin and training endpoints with stronger authorization.
-   Use pagination for registry listings.
-   Do not expose internal stack traces or secrets in API errors.

------------------------------------------------------------------------

## 12. Python SDK specification

### 12.1 Intended use

The SDK should support:

-   Embedded local inference.
-   Remote IDRE API invocation.
-   Data source registration.
-   Metadata synchronization.
-   Routing and plan validation.
-   Feedback submission.

### 12.2 Example interface

``` python
from idre import DataRouter, RouterConfig

config = RouterConfig(
    mode="api",
    base_url="https://idre.example.com",
    api_key="YOUR_SECRET_FROM_SECRET_MANAGER",
    timeout=5.0
)

router = DataRouter(config)

result = router.route(
    prompt="Find customers who purchased Product A",
    history=[],
    user_context=trusted_user_context
)

print(result.retrieval_strategy)
print(result.execution_plan)
```

The example credential is a placeholder. Production credentials must
come from a secure secret provider and must never be committed to source
control.

### 12.3 Proposed SDK methods

``` python
router.register_datasource(source_definition)
router.get_datasource(datasource_id)
router.update_datasource(datasource_id, updates)
router.sync_metadata(datasource_id)
router.route(prompt, history, user_context)
router.validate_plan(plan)
router.submit_feedback(feedback)
router.health()
```

### 12.4 SDK design requirements

-   Typed public interfaces.
-   Stable exception classes.
-   Configurable timeouts and retries.
-   Structured response objects.
-   Async client support.
-   No implicit logging of prompts or sensitive context.
-   Clear distinction between local and remote execution modes.
-   Semantic versioning.

------------------------------------------------------------------------

## 13. LangGraph and agent integrations

The core IDRE package must not require LangGraph. Integration adapters
should be optional modules.

### 13.1 LangGraph flow

``` mermaid
flowchart TD
    A["User Input"] --> B["Conversation Manager"]
    B --> C["IDRE Routing Node"]
    C --> D{"Retrieval Strategy"}
    D --> E["SQL Agent"]
    D --> F["Vector Agent"]
    D --> G["Hybrid / Multi-source Workflow"]
    E --> H["Aggregator"]
    F --> H
    G --> H
    H --> I["Reranker"]
    I --> J["LLM Response Generator"]
    J --> K["Final Answer"]
```

### 13.2 Adapter requirements

-   Map host graph state to IDRE request schema.
-   Call SDK or REST API.
-   Return a typed routing result.
-   Provide conditional routing helpers.
-   Preserve request and trace IDs.
-   Handle timeout, low-confidence and policy errors.
-   Never bypass host authorization or downstream data-plane controls.

### 13.3 Future integrations

-   LangChain Tool.
-   CrewAI Tool.
-   MCP server.
-   Custom Python agent interface.
-   JavaScript/TypeScript REST client.

------------------------------------------------------------------------

## 14. Security, privacy and governance

Security is a release requirement, not an optional enhancement.

### 14.1 Identity and authorization

Support:

-   RBAC: role-based access control.
-   ABAC: attribute-based access control.
-   Tenant isolation.
-   Source-level permissions.
-   Schema, table and column restrictions where required.
-   Collection-level permissions.
-   Row-level and document-level policy references.

### 14.2 Trust boundaries

1.  Authenticate the host application or user.
2.  Resolve tenant and subject from trusted identity claims.
3.  Retrieve effective permissions from a trusted policy source.
4.  Filter candidate sources before ranking.
5.  Validate selected sources and operations after ranking.
6.  Require downstream retrieval agents to enforce row/document policies
    again.
7.  Audit decisions without recording unnecessary sensitive content.

The model must not receive authority to grant access. A relevance score
cannot override a policy denial.

### 14.3 SQL security

IDRE returns source and operation instructions, not arbitrary SQL.

The downstream SQL execution component must:

-   Use read-only accounts for read workloads.
-   Use parameterized values.
-   Validate generated SQL against an allowlist or SQL AST policy.
-   Restrict schemas, tables, columns and operations.
-   Apply row-level filters from trusted policy context.
-   Enforce timeouts, result limits and query cost limits.
-   Separate write workflows and require explicit authorization and
    approval.

### 14.4 Vector security

-   Apply document ACL filters before returning chunks.
-   Prevent tenant filter omission.
-   Validate filter fields against collection metadata.
-   Enforce source and collection permissions.
-   Treat retrieved text as untrusted content.
-   Keep retrieved instructions from overriding system or developer
    policies.

### 14.5 Secrets

-   Store only secret references in the registry.
-   Use a secrets manager or platform identity.
-   Rotate credentials.
-   Apply least privilege.
-   Never log credentials or connection strings.

### 14.6 Privacy and data retention

-   Minimize prompt and history retention.
-   Support configurable redaction and retention.
-   Avoid sending sensitive metadata to external embedding providers
    without approval.
-   Restrict access to training and feedback datasets.
-   Support deletion and correction workflows for retained user data.
-   Document tenant-specific data residency and retention settings.

### 14.7 Prompt injection and metadata poisoning

Descriptions, schema comments, collection metadata and retrieved
documents are data, not instructions.

-   Sanitize and validate registry inputs.
-   Treat metadata as untrusted content.
-   Do not concatenate registry text into privileged system
    instructions.
-   Restrict registry write access.
-   Audit metadata changes.
-   Test malicious and misleading metadata examples.

------------------------------------------------------------------------

## 15. Observability and audit

### 15.1 Trace stages

Each route should produce spans or equivalent trace events for:

1.  Request validation.
2.  Identity and policy resolution.
3.  Context processing.
4.  Embedding generation.
5.  Candidate retrieval.
6.  Intent classification.
7.  Dataset ranking.
8.  Strategy classification.
9.  Policy validation.
10. Plan generation.

### 15.2 Metrics

  Metric                    Description
  ------------------------- ----------------------------------------
  routing_requests_total    Number of routing requests
  routing_latency_ms        End-to-end routing latency
  candidate_count           Number of candidate sources
  selected_source_count     Number of selected sources
  low_confidence_total      Abstention and clarification frequency
  policy_denial_total       Blocked source or operation requests
  model_error_total         Model inference errors
  registry_sync_failures    Metadata synchronization failures
  model_version_usage       Traffic by deployed model version
  feedback_verified_total   Reviewed feedback count

### 15.3 Audit event fields

-   Request ID.
-   Trace ID.
-   Tenant ID.
-   Pseudonymous subject ID where appropriate.
-   Timestamp.
-   Registry version.
-   Model and feature versions.
-   Candidate source IDs.
-   Selected source IDs.
-   Policy outcome.
-   Routing status.
-   Latency.
-   Reviewer/feedback reference, if applicable.

Avoid logging raw prompts, conversation history, sensitive schema
details or retrieved records by default. Provide configurable,
access-controlled diagnostic logging when necessary.

------------------------------------------------------------------------

## 16. Evaluation and acceptance criteria

The following are proposed initial engineering targets. They must be
validated on representative, held-out datasets before being treated as
release gates.

  Metric                                                     Initial target
  -------------------------------------------------------- ----------------
  Intent Macro-F1                                                  \>= 0.90
  Dataset Recall@5                                                 \>= 0.95
  Dataset NDCG@5                                                   \>= 0.90
  Strategy Macro-F1                                                \>= 0.90
  Unauthorized source selection after policy enforcement                  0
  API routing latency p95                                        \<= 500 ms
  Service availability target                                     \>= 99.5%

Latency assumes warm models, a bounded metadata index, local or
low-latency embedding inference and no external LLM call in the critical
routing path.

### 16.1 Evaluation datasets

Include:

-   Common single-source queries.
-   Multi-intent queries.
-   SQL-only queries.
-   Vector-only queries.
-   Hybrid queries.
-   Parallel and sequential workflows.
-   Context-dependent follow-up questions.
-   Ambiguous queries.
-   Unseen dataset descriptions.
-   New tenant environments.
-   Unauthorized-source attempts.
-   Stale or unavailable metadata.
-   Prompt injection and metadata poisoning cases.

### 16.2 Metrics definitions

-   **Intent Macro-F1:** Average F1 across intent classes.
-   **Recall@K:** Fraction of relevant sources found in top K
    candidates.
-   **NDCG@K:** Ranking quality with graded relevance labels.
-   **Strategy Macro-F1:** Balanced performance across retrieval
    strategy classes.
-   **Unauthorized source selection:** Must remain zero after
    deterministic policy validation.
-   **Latency p95:** 95th percentile end-to-end routing time.

### 16.3 Release gates

A model release requires:

1.  Data quality checks passed.
2.  Evaluation split and provenance recorded.
3.  No regression in critical routing classes.
4.  Security tests passed.
5.  Latency and memory budgets met.
6.  Model artifact and feature schema versioned.
7.  Rollback artifact available.
8.  Approval from the designated ML and product owners.

Use shadow mode before enabling a new model for production decisions.

------------------------------------------------------------------------

## 17. Performance and infrastructure requirements

### 17.1 Initial development environment

  Resource     Suggested baseline
  ------------ --------------------
  CPU          4 vCPU
  RAM          8 GB
  Storage      30--50 GB
  GPU          Not required
  OS           Ubuntu 24.04
  Deployment   Docker Compose

### 17.2 Scaling considerations

-   Keep inference stateless where practical.
-   Cache registry metadata and embeddings with version-aware
    invalidation.
-   Bound candidate count and prompt size.
-   Use asynchronous jobs for metadata synchronization and model
    training.
-   Separate training workloads from online inference.
-   Scale API workers independently from model training.
-   Use health checks and graceful model reloads.
-   Support horizontal deployment for API workers.
-   Benchmark CPU and memory usage under realistic concurrency.

### 17.3 Availability behavior

If a component is unavailable:

  -----------------------------------------------------------------------
  Failure                             Expected behavior
  ----------------------------------- -----------------------------------
  Registry unavailable                Fail closed; do not route using
                                      unknown source metadata

  Policy service unavailable          Fail closed

  Embedding model unavailable         Use approved fallback or return
                                      controlled error

  Ranker unavailable                  Use validated baseline only if
                                      policy permits

  Strategy model unavailable          Use conservative rules baseline

  Source metadata stale               Mark source ineligible or require
                                      refresh based on policy

  Telemetry unavailable               Continue only if audit/security
                                      requirements remain satisfied
  -----------------------------------------------------------------------

Fallbacks must be explicit, observable and tested. Never fall back to an
unfiltered source list.

------------------------------------------------------------------------

## 18. Development roadmap and work packages

Suggested schedule: approximately 8--12 weeks for an initial
implementation by one experienced Python/ML developer, subject to scope,
data availability and review capacity. Parallel team delivery may
shorten calendar time but adds integration coordination.

### Phase 1 --- Foundation

**Work packages**

-   Repository and package setup.
-   FastAPI application.
-   Metadata registry database and migrations.
-   Source registration APIs.
-   Registry validation.
-   Tenant and identity integration.
-   Policy engine interface.
-   Unit tests and CI pipeline.

**Deliverable:** Working metadata registry and secured service skeleton.

### Phase 2 --- Semantic routing baseline

**Work packages**

-   Metadata normalization.
-   Embedding generation.
-   FAISS index.
-   Candidate retrieval.
-   Similarity-based ranking.
-   Rule-based strategy selection.
-   Initial retrieval plan schema.
-   Baseline evaluation set.

**Deliverable:** Functional semantic router without trained ranking
models.

### Phase 3 --- ML development

**Work packages**

-   Training record schema and data validation.
-   Intent classifier.
-   LightGBM ranker.
-   Strategy classifier.
-   Confidence calibration.
-   MLflow experiments and registry.
-   Offline evaluation and error analysis.

**Deliverable:** Hybrid ML routing engine.

### Phase 4 --- Agentic integration and distribution

**Work packages**

-   Execution DAG planner.
-   Plan validator.
-   Python SDK.
-   REST API stabilization.
-   LangGraph adapter.
-   Integration examples.
-   SDK documentation.

**Deliverable:** Reusable SDK and API integration package.

### Phase 5 --- Production readiness

**Work packages**

-   Docker deployment.
-   OpenTelemetry instrumentation.
-   Security review and penetration tests.
-   Load and latency tests.
-   Feedback pipeline.
-   Model promotion and rollback.
-   Operational runbooks.

**Deliverable:** Production-ready IDRE 1.0.

------------------------------------------------------------------------

## 19. Team responsibilities and work distribution

The project should be split into workstreams with explicit ownership and
interface contracts.

  -----------------------------------------------------------------------
  Workstream              Primary responsibility  Key deliverables
  ----------------------- ----------------------- -----------------------
  Architecture / Product  Scope, interfaces and   Architecture decisions,
                          design governance       acceptance criteria

  Backend                 API, registry, SDK and  FastAPI, migrations,
                          plan generation         SDK

  ML Engineering          Features, training and  Intent, ranker and
                          inference               strategy models

  Data Engineering        Metadata ingestion and  Registry sync, labelled
                          training data           datasets

  Security                Identity, RBAC/ABAC and Policy integration,
                          threat model            security tests

  DevOps / MLOps          Packaging, CI/CD and    Docker, MLflow,
                          model lifecycle         deployment

  QA                      Functional, regression  Test plans and release
                          and performance tests   evidence

  Integration             LangGraph and host      Integration examples
                          application adapters    and compatibility tests
  -----------------------------------------------------------------------

### 19.1 Interface ownership

-   Backend owns API and Pydantic contracts.
-   Data engineering owns registry metadata quality and synchronization.
-   ML engineering owns feature schema and model artifact contracts.
-   Security owns policy semantics and authorization integration.
-   Integration engineering owns host-framework state mapping.
-   Architecture owner approves breaking changes to shared contracts.

### 19.2 Team handoff requirements

Every module handoff must include:

-   Purpose and scope.
-   Public interfaces.
-   Input/output schemas.
-   Error behavior.
-   Configuration.
-   Security assumptions.
-   Unit and integration tests.
-   Version and compatibility notes.
-   Operational instructions.

### 19.3 Definition of done

A work item is complete only when:

-   Code is reviewed.
-   Tests pass.
-   API or module contract is documented.
-   Security implications are reviewed.
-   Telemetry is added where appropriate.
-   Configuration and deployment instructions are updated.
-   Acceptance criteria are demonstrated.

------------------------------------------------------------------------

## 20. Repository and package structure

Recommended monorepo layout:

``` text
intelligent-data-router/
│
├── README.md
├── pyproject.toml
├── Dockerfile
├── docker-compose.yml
├── .env.example
│
├── config/
│   ├── app_config.yaml
│   ├── model_config.yaml
│   ├── routing_config.yaml
│   └── security_config.yaml
│
├── src/
│   └── idre/
│       ├── __init__.py
│       ├── api/
│       ├── registry/
│       ├── context/
│       ├── feature_engineering/
│       ├── models/
│       ├── training/
│       ├── security/
│       ├── routing/
│       ├── feedback/
│       ├── monitoring/
│       └── integrations/
│           ├── langgraph/
│           └── langchain/
│
├── sdk/
│   └── python/
│
├── datasets/
│   ├── raw/
│   ├── processed/
│   └── evaluation/
│
├── model_artifacts/
│   ├── intent/
│   ├── ranking/
│   └── strategy/
│
├── migrations/
├── schemas/
├── examples/
│   ├── sdk_local/
│   ├── sdk_remote/
│   └── langgraph/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── security/
│   └── performance/
│
└── docs/
    ├── architecture.md
    ├── api_specification.md
    ├── ml_model_design.md
    ├── training_requirements.md
    ├── security_design.md
    ├── development_plan.md
    └── operations_runbook.md
```

Use `src` layout and package metadata in `pyproject.toml`. The exact
monorepo or multi-repository approach can be chosen by the engineering
team; preserve the package boundaries either way.

------------------------------------------------------------------------

## 21. Configuration requirements

Example `routing_config.yaml`:

``` yaml
routing:
  max_candidates: 30
  max_selected_sources: 5
  default_candidate_limit: 10
  allow_multi_source: true
  enable_abstention: true

models:
  embedding:
    name: sentence-transformers/all-MiniLM-L6-v2
    device: cpu

  intent:
    artifact: models/intent/current

  ranking:
    artifact: models/ranking/current

  strategy:
    artifact: models/strategy/current

registry:
  backend: postgresql
  metadata_index: faiss

security:
  fail_closed_on_policy_error: true
  require_tenant_context: true
  require_downstream_authorization: true

observability:
  enable_tracing: true
  capture_raw_prompts: false
```

All configuration values must be validated at startup. Secrets must be
supplied through a secret provider or environment injection, not stored
in this file.

------------------------------------------------------------------------

## 22. Testing strategy

### 22.1 Unit tests

-   Registry CRUD and validation.
-   Metadata normalization.
-   Embedding generation.
-   Candidate filtering.
-   Intent prediction.
-   Ranking and threshold logic.
-   Strategy classification.
-   Policy evaluation.
-   DAG construction and validation.
-   Response serialization.

### 22.2 Integration tests

-   FastAPI to registry DB.
-   Registry to metadata embedding index.
-   SDK to REST API.
-   Router to policy service.
-   Router to model artifacts.
-   LangGraph adapter to routing API.
-   Metadata refresh and index invalidation.

### 22.3 Security tests

-   Tenant isolation.
-   Forged role or permission claims.
-   Unauthorized source IDs.
-   Unauthorized table and collection requests.
-   Missing row/document filters.
-   Prompt injection in metadata.
-   Registry poisoning.
-   Secret leakage in logs.
-   Training endpoint authorization.
-   Excessive request size and denial-of-service cases.

### 22.4 Performance tests

Measure:

-   Cold and warm model loading.
-   Embedding latency.
-   Candidate retrieval latency.
-   Ranking latency.
-   Full route p50/p95/p99.
-   Throughput under concurrency.
-   Memory per worker.
-   Registry size scaling.
-   Metadata synchronization time.

### 22.5 Regression tests

Maintain a fixed, versioned suite of representative routing cases.
Compare every model release against the previous production version and
investigate material regressions by intent, domain, source type and
tenant environment.

------------------------------------------------------------------------

## 23. Risks and mitigations

  -----------------------------------------------------------------------
  Risk                    Impact                  Mitigation
  ----------------------- ----------------------- -----------------------
  Poor metadata           Incorrect source        Metadata quality rules
  descriptions            ranking                 and review

  Insufficient training   Weak generalization     Human-labelled
  labels                                          evaluation set

  New unseen datasets     Ranking degradation     Semantic candidate
                                                  retrieval and
                                                  generalization tests

  Conversation ambiguity  Wrong context           Context resolution and
                                                  abstention

  Permission mismatch     Data exposure           Deterministic policy
                                                  enforcement and
                                                  downstream checks

  Stale registry          Invalid routing         Versioning, health and
                                                  synchronization

  Model drift             Reduced accuracy        Monitoring and periodic
                                                  evaluation

  Synthetic label bias    Misleading evaluation   Human review and
                                                  independent test sets

  Cross-source dependency Failed workflow         DAG validation and
  errors                                          integration tests

  External model outage   Routing failure         Local embedding
                                                  baseline and controlled
                                                  fallback

  Prompt injection in     Policy manipulation     Treat metadata as
  metadata                                        untrusted data
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 24. Future roadmap

Potential releases after 1.0:

### IDRE 1.1

-   Automated schema discovery.
-   Additional RDBMS and vector connectors.
-   Cross-encoder reranking.
-   Improved multilingual routing.
-   Enhanced metadata quality scoring.

### IDRE 1.2

-   Graph-based dataset relationship discovery.
-   Cost-aware retrieval planning.
-   Source health-aware routing.
-   More advanced dependency planning.
-   Model-specific tenant configuration.

### IDRE 2.0

-   MCP server integration.
-   Advanced domain-specific adapters.
-   Automated routing evaluation.
-   Human-in-the-loop review console.
-   Controlled online learning workflows.
-   Enterprise policy integrations.

Future features must preserve the central separation between ML
relevance ranking and deterministic authorization.

------------------------------------------------------------------------

## 25. Initial release acceptance checklist

### Registry and backend

-   [ ] Register, update, list and deactivate data sources.
-   [ ] Store relational schema metadata.
-   [ ] Store vector collection metadata.
-   [ ] Version registry snapshots.
-   [ ] Keep credentials outside searchable metadata.
-   [ ] Synchronize metadata and embeddings.

### ML

-   [ ] Generate metadata embeddings.
-   [ ] Retrieve candidate datasets.
-   [ ] Train and evaluate intent classifier.
-   [ ] Train and evaluate dataset ranker.
-   [ ] Train and evaluate strategy classifier.
-   [ ] Support multiple selected datasets.
-   [ ] Support abstention and low-confidence status.
-   [ ] Track model and feature versions.

### Security

-   [ ] Authenticate service callers.
-   [ ] Resolve trusted tenant and user context.
-   [ ] Enforce RBAC/ABAC.
-   [ ] Enforce source-level restrictions.
-   [ ] Support row/document policy references.
-   [ ] Fail closed when authorization cannot be established.
-   [ ] Audit routing decisions.
-   [ ] Pass downstream authorization requirements to host applications.

### API and SDK

-   [ ] Publish OpenAPI documentation.
-   [ ] Implement route endpoint.
-   [ ] Implement feedback endpoint.
-   [ ] Implement source registration endpoints.
-   [ ] Publish typed Python SDK.
-   [ ] Support local and remote SDK modes.
-   [ ] Provide example integration.

### Operations

-   [ ] Docker deployment.
-   [ ] Health and readiness endpoints.
-   [ ] OpenTelemetry instrumentation.
-   [ ] MLflow model tracking.
-   [ ] Automated tests and CI.
-   [ ] Model rollback procedure.
-   [ ] Deployment and operations documentation.

------------------------------------------------------------------------

## 26. Final architectural decisions

The following decisions form the proposed IDRE 1.0 baseline:

1.  Build a hybrid ML router, not a single multiclass database
    classifier.
2.  Use metadata embeddings for candidate generation.
3.  Use LightGBM learning-to-rank for multi-dataset relevance ranking.
4.  Use a separate intent classifier and retrieval strategy classifier.
5.  Keep authorization deterministic and independent of ML.
6.  Generate structured retrieval plans, not executable SQL.
7.  Represent multi-source execution as a validated DAG.
8.  Keep the core package independent of LangGraph and LLM providers.
9.  Provide both a Python SDK and REST API.
10. Track training data, features, models, registry snapshots and
    routing decisions.
11. Start with a semantic/rule-based baseline and introduce trained
    models after a labelled evaluation set exists.
12. Require downstream retrieval components to re-enforce access
    controls.

### Product success definition

A new Agentic AI project should be able to register its data sources,
connect its trusted identity and authorization context, submit a user
prompt and receive a validated retrieval plan without implementing its
own database-selection logic.

------------------------------------------------------------------------

## 27. Suggested team ownership summary

  -----------------------------------------------------------------------
  Team                                Primary documents / deliverables
  ----------------------------------- -----------------------------------
  Architecture                        This specification, architecture
                                      decisions, contracts

  Backend                             Registry DDL, migrations, FastAPI,
                                      SDK

  ML                                  Feature schema, training pipeline,
                                      model artifacts, evaluation

  Data Engineering                    Metadata ingestion, schema
                                      synchronization, labelled examples

  Security                            Threat model, RBAC/ABAC
                                      integration, security acceptance

  DevOps / MLOps                      Docker, CI/CD, MLflow,
                                      observability, release process

  QA                                  Test strategy, regression suite,
                                      performance and security evidence

  Integration                         LangGraph adapter, host workflow
                                      examples
  -----------------------------------------------------------------------

**Document ownership:** IDRE technical architecture owner.\
**Change management:** Changes to public API contracts, retrieval-plan
schema, feature schema or authorization boundaries require review by the
relevant workstream owners.\
**Versioning:** Use semantic versioning for SDK/API contracts and
explicit versions for registry, feature and model artifacts.

------------------------------------------------------------------------

*End of specification.*
