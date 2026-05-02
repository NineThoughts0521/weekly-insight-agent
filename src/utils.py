from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np


OUTPUT_DIR = Path("outputs")


def ensure_output_dir() -> Path:
    """Create output directory when missing."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return OUTPUT_DIR


def to_serializable(obj: Any) -> Any:
    """Convert numpy/pandas scalar values to JSON-safe values."""
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, dict):
        return {k: to_serializable(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [to_serializable(v) for v in obj]
    return obj


def save_markdown(markdown_text: str, output_path: str = "outputs/weekly_report.md") -> str:
    """Persist markdown report to disk and return absolute path."""
    ensure_output_dir()
    target = Path(output_path)
    target.write_text(markdown_text, encoding="utf-8")
    return str(target.resolve())


def metrics_payload_to_json(metrics_payload: dict[str, Any]) -> str:
    """Dump metrics payload for prompt input."""
    safe_payload = to_serializable(metrics_payload)
    return json.dumps(safe_payload, ensure_ascii=False, indent=2)


def validate_metrics_consistency(metrics_payload: dict[str, Any]) -> list[str]:
    """Simple consistency checks for the workflow validation stage."""
    issues: list[str] = []
    datasets = metrics_payload.get("datasets", [])

    for ds in datasets:
        name = ds.get("dataset", "unknown")
        total = ds.get("total")
        if total is None:
            issues.append(f"{name}: missing total metric")
            continue

        top_items = ds.get("top_categories", [])
        top_sum = sum(float(item.get("value", 0)) for item in top_items)
        if top_sum > float(total) * 1.001:
            issues.append(f"{name}: top categories sum ({top_sum:.2f}) > total ({float(total):.2f})")

        mom = ds.get("period_change", {})
        prev_val = mom.get("previous_period_value")
        curr_val = mom.get("current_period_value")
        if prev_val is not None and curr_val is not None:
            if float(prev_val) < 0 or float(curr_val) < 0:
                issues.append(f"{name}: period values contain negative numbers, please verify source data")

    return issues
