# IDRE: Intelligent Data Routing Engine

IDRE reads a question and its conversation history and returns a plan: which data sources to use,
in what order, and whether to ask the user something first. It does not run queries.

Current state: untrained baseline router. See `docs/MODEL_PLAN.md` for scores and next steps.

## Set up

```powershell
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pip install -e .
```

The first run downloads the embedding model (`all-MiniLM-L6-v2`) from Hugging Face. After that it runs
locally on the CPU, and prompts are not sent anywhere.

## Use

```python
from idre.router import Router

router = Router()
plan = router.route(
    "Find customers who complained about Product B",
    history=[],
    allowed_sources={"DS001", "DS002", "DS004"},   # from your policy service
)
print(plan.to_dict())
```

What the host application must do:

- Get `allowed_sources` from a trusted policy service, never from the user. It has no default.
- Enforce row, column and document permissions again when it runs the plan.
- When `count_check_required` is true, get the real authorized count and call
  `router.policy.outcome(count)`. The plan's own outcome is only an estimate.
- Apply `page_size` to the final result only, not to intermediate steps.
- Check `access_limited`. If true, the answer would be incomplete because a needed source is denied.

## Commands

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python scripts\validate_prompts.py datasets\review\IDRE_Validation_Prompts_500_v2.2_draft.json
.venv\Scripts\python scripts\evaluate_router.py --split dev --errors
```

Keep `--split test` for final checks. Tuning against it makes its scores meaningless.

## Settings

- `config/routing_config.yaml`: page size and result limits.
- `config/installation/`: sources, data model, extra search terms, and words that need a definition.
