"""Operational settings. They are business rules and are never learned or changed by a model."""
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PATH = ROOT / "config/routing_config.yaml"


@dataclass(frozen=True)
class RetrievalPolicy:
    default_page_size: int = 50
    max_auto_retrieval_rows: int = 500
    max_page_size: int = 100
    allow_pagination: bool = True
    large_result_action: str = "ASK_FOR_FILTER"
    include_total_count: bool = True
    version: str = "unversioned"

    def __post_init__(self):
        sizes = (self.default_page_size, self.max_page_size, self.max_auto_retrieval_rows)
        if any(type(n) is not int for n in sizes) or not 0 < sizes[0] <= sizes[1] <= sizes[2]:
            raise ValueError("Need 0 < default_page_size <= max_page_size "
                             "<= max_auto_retrieval_rows")
        if self.large_result_action != "ASK_FOR_FILTER":
            raise ValueError(f"Unsupported large_result_action: {self.large_result_action}")

    def outcome(self, rows):
        """Outcome for a number of matching rows, counted after filters and permissions."""
        if rows > self.max_auto_retrieval_rows:
            return "SCOPE_CONFIRMATION_REQUIRED"
        if rows > self.default_page_size:
            # Without pagination the rest could not be reached, so ask for a narrower scope.
            return ("READY_WITH_PAGINATION" if self.allow_pagination
                    else "SCOPE_CONFIRMATION_REQUIRED")
        return "READY"


def load_policy(path=DEFAULT_PATH, overrides=None):
    """Read the YAML settings. `overrides` holds an application's own retrieval values."""
    settings = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    scope = settings["missing_scope"]
    if (scope["default_action"] != "USE_ALL_CURRENT_AUTHORIZED_DATA"
            or scope["add_implicit_date_range"]):
        raise ValueError("Only the USE_ALL_CURRENT_AUTHORIZED_DATA default is supported")
    values = {**settings["retrieval"], **(overrides or {})}
    return RetrievalPolicy(**values, version=settings["policy_version"])
