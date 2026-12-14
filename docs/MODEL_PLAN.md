# IDRE model plan

Updated 2026-12-14 for the v2 inputs. **Training the engine's own model is on hold** until the schema is verified and the
labels are reviewed. Label definitions are agreed, and the data loader and untrained router are built. Open issues are in `IDRE_v2_Review_and_Issue_Log.md`.

Scope: build, train and evaluate the routing model for the four registered sources.
The REST API, SDK, LangGraph adapter and deployment come later. All work runs inside `main/`.

## 1. What the model does

Input: prompt, history, source registry, metadata, and the user's allowed sources.

Output: a routing plan containing the selected sources, each source's retrieval type,
the execution mode, the step order, and a clarification or no-match status.

```
prompt + history
  -> resolve follow-up references        rules
  -> remove sources the user cannot use  rules, never ML
  -> score each remaining source         trained model A
  -> clarify, no match, or select        threshold + rules
  -> parallel or sequential              trained model B
  -> step order                          metadata relationships
  -> validated plan
```

## 2. What the two prompt sets show

| | v1 | v2 |
|---|---|---|
| Rows | 500 | 500 |
| Distinct prompt and history pairs | 500 | 91 |
| Approximate prompt families | 260 | 41 |
| Labels checked by a person | Yes, as reported by the project owner | No |
| Label definitions | Old (`HYBRID` means any multi-source) | Current |
| Written against the v2 schema | No | Yes |

Neither set can be used for training as it stands. v2 has the right definitions and better coverage
of clarification, permission and no-match cases, but too little variety. v1 has the variety, but its
labels use old definitions and some prompts need fields that v2 does not have.

**Recommended dataset:** the 91 distinct v2 cases plus the v1 prompts, all reviewed against the
verified schema and current definitions, plus new wording for thin categories.

Findings that still shape the design:

- Strategy follows from the selected sources and their types, so no strategy model is needed.
- There are no intent labels, so there is no intent model in the first version.
- Relevance is yes/no, so a binary scorer fits better than LambdaMART.
- History changes the answer and must be a model input.
- Step order appears only in free-text notes. Derive it from relationships, then check it.

### Quick baseline (v1 labels only)

TF-IDF and logistic regression with one classifier per source, 5-fold cross-validation by family:
76% exact source set and 0.88 per-source macro-F1. A random split scored up to 15 points higher
because of repeated prompts, so random splits must not be used. Recalculate this after relabelling.

## 3. Gaps to close before training

1. Verify the v2 data model against the real MySQL tables and vector index.
2. Measure how often complaints carry a `customer_id` and `order_id`, and define the product-ID map.
3. Add approximate row counts to `datasources.json`.
4. Review the labels in the v2.2 draft and the 14 policy test cases, test cases first.
5. Fix the 40 v2 rows with unfilled placeholders.
6. Add a role-to-source permission file. None exists yet.

## 4. Models

### Model A: source scorer

- One yes/no score per (prompt, source) pair: four rows per prompt.
  Clarification and no-match prompts are excluded from training and used to set the threshold.
- Features: embedding similarity between the prompt and each table or collection (maximum and
  mean), the same for the previous substantive turn, business-term overlap, and whether a
  mentioned entity exists in the source.
- `datasource_id` is not a feature, so that a new source can be scored from its metadata.
- Embeddings: pretrained `all-MiniLM-L6-v2`, not fine-tuned.
- Compare logistic regression with a small LightGBM model. Keep the simpler one unless
  LightGBM is clearly better.
- Reference: one classifier per fixed source, as in the quick baseline. If it beats the pair
  model by a wide margin, the metadata is too thin.

### Model B: execution mode

- Runs only when two or more sources are selected.
- Logistic regression on the prompt embedding, selected source types and dependency cues such as
  "highest", "those" and "which customers".
- Compare with a rule that predicts sequential unless both sides are independently specified.

### Rules

- **Clarification:** a reference has nothing to resolve to, or an essential detail is missing. The plan
  then selects no source and returns candidates, a reason and a question.
- **Missing period or scope:** use all current matching data the user may access, as set in
  `config/routing_config.yaml`. The model never decides this.
- **Identifier lookup:** if a source needs an ID and the user gave a name, add a lookup step first.
- **No match:** no source passes the threshold and the requested entity is not in the metadata.
- **Step order:** the source that defines the filter set runs first, joined using the metadata
  relationships. If no join path exists, the plan says so.

## 5. Evaluation

- Lock a 15% test set by family before any tuning, and use it once.
- Use 5-fold cross-validation by family on the other 85%.
- With about 75 test prompts, a score near 80% carries roughly +/- 9 points of error.
  The 41 v2 families alone would leave only about 6 families for testing, which is too few.
- Leave-one-source-out: train on three sources and score the fourth.
- Report follow-ups, multi-source and clarification prompts separately.

Baselines below come from v1 labels and must be recalculated.

| Metric | Proposed prototype target |
|---|---|
| Exact source set | >= 85% (baseline 76%) |
| Per-source macro-F1 | >= 0.92 (baseline 0.88) |
| Source recall (required sources not missed) | >= 0.95 |
| Execution mode macro-F1 | >= 0.85 (baseline 0.81) |
| Unauthorized source in a plan | 0 |
| Routing time p95 on CPU | <= 500 ms |

### Experimental starter model for Hugging Face, 2026-12-14

A separate source selector was trained so that other projects can fine-tune it on their own sources.
The router does not use it. It was trained on the development split only, with unreviewed v2 labels
and v1 source labels, so it does not complete step 6. `scripts/export_huggingface_data.py` writes its
data files.

| | Exact source set | Macro-F1 | Source recall |
|---|---|---|---|
| 5-fold cross-validation by family, development split | 73.1% | 0.911 | 90.4% |
| Locked test, 83 cases with a source, scored once | 84.3% | 0.943 | 90.4% |
| Untrained router, same 83 cases | 88.0% | 0.916 | 85.6% |

### Untrained router, measured on 2026-12-14

| | v2.2 and policy, test | v1 sources and status, test |
|---|---|---|
| Cases | 17 | 72 |
| Exact sources and status | 94% | 86% |
| Per-source macro-F1 | 0.95 | 0.96 |
| Source recall | 95% | 92% |
| Execution mode, when sources are correct | 5 of 5 | 18 of 27 |

Read these as provisional:

- The labels are unreviewed (v2) or use older definitions (v1). 112 outdated v1 cases and 4 cases
  with placeholders were left out (7 outdated ones from the test set).
- No rule or threshold was changed because of a test result. The test set was rerun only to confirm
  that a step-order fix left its scores unchanged. However, many of the prompts had been read during
  earlier data checks, so the rules are not fully independent. Expect lower scores on new wording.
- They are not comparable with the 76% baseline above, which used all v1 cases.
- Nearly all follow-up questions are in the development set, because they are linked to each other.

Known weak points: topics with no registered term ("battery life", "overheating"), parallel versus
sequential in new wording, "high-value customers" (v1 labels assume sales data, but IDRE now asks), and entities that are not registered ("shipment
tracking locations").

## 6. Steps

| # | Work | Who | Done when | Estimate |
|---|---|---|---|---|
| 1 | Verify the schema and version the data model | Data owner | Open checks in the issue log are closed | Depends on access |
| 2 | Agree label definitions | Project owner | **Done** 2026-12-14 | - |
| 3 | Review the 105 cases in the sheet, then the v1 prompts | Reviewers | Every label has a reviewer and date | Depends on reviewers |
| 4 | Label checker, loader and locked split by family | Development | **Done** 2026-12-14 | - |
| 5 | Embedding and rules router, no training | Development | **Done** 2026-12-14, rescore after review | - |
| 6 | Train and compare Model A | Development | Beats step 5 and the recalculated baseline | 2-3 days |
| 7 | Model B, clarification, no-match and step-order rules | Development | Scored separately and end to end | 2 days |
| 8 | Error review and label fixes | Both | Errors grouped by cause | 2-3 days |
| 9 | Test on unseen schemas and source configurations | Development | Results reported separately | 1-2 days |
| 10 | Final test, saved model, `route()` function | Development | One call returns a validated plan | 1-2 days |

Remaining development work totals about 8-12 days.

## 7. Folder layout

```
main/
  config/routing_config.yaml       business rules and limits
  config/installation/             sources, data model, extra search terms, glossary
  config/installation/archive/v1/  replaced datasource_metadata.json
  datasets/raw/                    v1 and v2 prompt files, never edited
  datasets/review/                 v2.2 draft, policy test cases, review sheets, draft comparison
  datasets/processed/              locked test split
  docs/                            specification, v2 configuration, issue log, this plan
  docs/archive/                    earlier versions of these documents
  model_artifacts/                 saved models and metrics
  scripts/                         label checker, split maker, router evaluation
  src/idre/                        code
  tests/
```

Installed so far: PyYAML, numpy, sentence-transformers, pytest. Training will add lightgbm.
FAISS, MLflow, XGBoost and LangGraph are not needed at this size.

## 8. Decisions

Settled:

- The four strategy labels are mutually exclusive. `SQL_ONLY` means exactly one relational source.
- Clarification rows select no sources. Candidates, reason and question have their own fields.
- Looking up an identifier is an execution step, so plans that depend on it are sequential.
- A missing period or scope uses all current authorized data by default, as a configurable policy.
- Labels are not converted or carried over automatically.
- Default page size is 50 and automatic retrieval stops at 500 rows. Both can be overridden.
- The 17 priority 1 cases and the 79 v1 test cases are the locked test set. None is used for training.
- Broad but clear requests are routed. Large results are an execution outcome, not a clarification.

Open:

1. Approximate row counts for the nine registered entities.
2. An approved definition of "high-value customer" (L13). IDRE asks the user until then.
3. Approval of the extra search terms in `business_terms.yaml` and the entries in `business_glossary.yaml`.
