# IDRE Installation Configuration & Training Data

## 1. Purpose

This note describes the configuration data required when installing the
Intelligent Data Routing Engine (IDRE) for a new Agentic AI application.

**Core principle:** Train shared routing models centrally, register data
sources per application, and enforce permissions deterministically at
runtime.

## 2. Required inputs

  -----------------------------------------------------------------------
  Input                   Purpose                 Updated when
  ----------------------- ----------------------- -----------------------
  Data-source registry    Lists databases, vector A source is added,
                          stores, capabilities    changed or removed
                          and connection          
                          references              

  Schema and metadata     Describes tables,       Schemas or metadata
                          columns, relationships, change
                          business terms and      
                          vector document fields  

  Tenant/user permissions Defines which tenants,  Users, roles or
                          users and roles may     policies change
                          access which sources    
                          and data                

  Human-validated prompts Provides reviewed       New validation examples
                          examples and expected   are collected
                          routing labels          
  -----------------------------------------------------------------------

### 2.1 Data-source registry

Register each source with fields such as:

-   `datasource_id`: stable identifier used in routing plans.
-   `name`, `type`, `engine`: source name and technology.
-   `connection_ref`: secret-manager reference; never store passwords or
    API keys here.
-   `database_name` or `index_name`: database or vector index.
-   `description`: business purpose of the source.
-   `capabilities`: for example `SQL`, `JOIN`, `AGGREGATION`,
    `VECTOR_SEARCH`, `METADATA_FILTER`.
-   `status`: active or inactive.

### 2.2 Schema and metadata

For relational databases, capture:

-   Database, schema and table names.
-   Column names and data types.
-   Primary and foreign keys.
-   Table and column descriptions.
-   Business terms and synonyms.
-   Relationships across tables and data sources.
-   Sensitivity classifications.

For vector stores, capture:

-   Collection or index name.
-   Document fields and descriptions.
-   Embedding model and vector dimensions.
-   Filterable metadata fields.
-   Tenant/document ownership fields where applicable.

Schema discovery can be automated. Business descriptions, synonyms and
relationships should be reviewed for accuracy.

### 2.3 Tenant and user permissions

Maintain trusted policy information for:

-   Application and tenant IDs.
-   User IDs and roles.
-   Allowed data sources, tables and collections.
-   Read/write permissions where applicable.
-   Row-level, column-level and document-level restrictions.

The ML model must never grant access. A trusted policy engine filters
candidate sources before routing, and downstream SQL/vector retrieval
components enforce permissions again.

## 3. Runtime routing flow

1.  Receive the user prompt, conversation history and trusted identity.
2.  Resolve context and retrieve the user's effective permissions.
3.  Use schema metadata and business descriptions to find candidate
    sources.
4.  Filter candidates to only authorized sources.
5.  Use IDRE models to rank sources and select a retrieval strategy.
6.  Return a validated retrieval plan to the host application.
7.  The host application's retrieval agents execute the plan and enforce
    access controls.
8.  Aggregate results and pass them to the LLM response generator.

IDRE returns a retrieval plan; it does not execute arbitrary SQL or
vector queries itself.

## 4. Training and evaluation data

Keep these datasets logically separate:

  -----------------------------------------------------------------------
  Dataset                             Role
  ----------------------------------- -----------------------------------
  Human-validated prompts             Supervised labels for intent,
                                      source selection, strategy and
                                      execution mode

  Source registry and metadata        Candidate discovery, embeddings and
                                      routing features

  Access policies                     Runtime authorization; not ML
                                      training labels
  -----------------------------------------------------------------------

Suggested initial split for 500 reviewed prompts:

-   70% training
-   15% validation
-   15% test

Split by query family or scenario, keeping related follow-up prompts
together to reduce data leakage. Treat this as a prototype dataset;
collect more examples before relying on production accuracy. Test with
unseen schemas and sources as well as the original four datasets.

Train or update models only when evaluation shows a need---for example,
new intent categories, new routing patterns or measurable accuracy
degradation. Adding a database or table should normally require
registry/metadata refresh and validation, not full model retraining.

## 5. Suggested installation package

``` text
idre_installation/
├── application.json
├── datasources/
│   ├── datasources.json
│   ├── mysql_metadata.json
│   └── vector_metadata.json
├── security/
│   ├── tenants.json
│   ├── users.json
│   ├── roles.json
│   └── access_policies.json
└── validation/
    └── human_validated_prompts.json
```

Use the sample JSON structures in the IDRE design notes as starting
templates. Validate configuration files against versioned JSON Schemas
before activation. Keep credentials in a secrets manager and do not
include real customer data or secrets in training files.

## 6. Recommended implementation sequence

1.  Finalize and review the human-validation prompt set.
2.  Define versioned JSON schemas for installation configuration.
3.  Implement database and vector-store registration.
4.  Implement schema discovery and metadata review.
5.  Build the metadata feature builder and candidate index.
6.  Implement trusted tenant/user policy resolution.
7.  Train and evaluate the initial intent, ranking and strategy models.
8.  Validate routing, authorization and unseen-source behavior before
    release.

**Design principle:** Train shared routing intelligence centrally,
configure data sources per application, refresh metadata as the
environment changes, and enforce permissions at runtime.
