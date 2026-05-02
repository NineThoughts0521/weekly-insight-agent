from __future__ import annotations

from io import BytesIO
from typing import Any

import pandas as pd


class DataCleaningError(Exception):
    """Raised when CSV parsing or cleaning fails."""


def _read_csv_with_fallback(file_bytes: bytes, file_name: str) -> pd.DataFrame:
    encodings = ["utf-8", "utf-8-sig", "gbk"]
    last_error: Exception | None = None

    for enc in encodings:
        try:
            return pd.read_csv(BytesIO(file_bytes), encoding=enc)
        except Exception as exc:  # pragma: no cover - robustness fallback
            last_error = exc

    raise DataCleaningError(f"CSV 读取失败: {file_name}. 可能是编码或格式问题。详情: {last_error}")


def _parse_ratio_as_datetime(series: pd.Series) -> float:
    parsed = pd.to_datetime(series, errors="coerce")
    return float(parsed.notna().mean())


def detect_schema(df: pd.DataFrame) -> dict[str, Any]:
    """Auto-detect likely date/numeric/category columns."""
    date_candidates: list[tuple[str, float]] = []
    numeric_cols: list[str] = []
    category_cols: list[str] = []

    for col in df.columns:
        col_data = df[col]
        if pd.api.types.is_datetime64_any_dtype(col_data):
            date_candidates.append((col, 1.0))
        elif pd.api.types.is_object_dtype(col_data):
            ratio = _parse_ratio_as_datetime(col_data)
            if ratio >= 0.6:
                date_candidates.append((col, ratio))

        numeric_candidate = pd.to_numeric(col_data, errors="coerce")
        numeric_ratio = float(numeric_candidate.notna().mean())
        if numeric_ratio >= 0.8:
            numeric_cols.append(col)

        unique_n = int(col_data.nunique(dropna=True))
        if 1 < unique_n <= min(50, max(2, len(df) // 2)):
            category_cols.append(col)

    date_col = sorted(date_candidates, key=lambda x: x[1], reverse=True)[0][0] if date_candidates else None

    if date_col in numeric_cols:
        numeric_cols.remove(date_col)
    category_cols = [c for c in category_cols if c != date_col]

    primary_numeric_col = numeric_cols[0] if numeric_cols else None
    primary_category_col = category_cols[0] if category_cols else None

    return {
        "date_col": date_col,
        "numeric_cols": numeric_cols,
        "category_cols": category_cols,
        "primary_numeric_col": primary_numeric_col,
        "primary_category_col": primary_category_col,
    }


def clean_dataframe(df: pd.DataFrame, schema: dict[str, Any]) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Apply basic cleaning: duplicates, null fill, date parsing."""
    cleaned = df.copy()
    cleaned.columns = [str(c).strip() for c in cleaned.columns]

    before_rows = len(cleaned)
    cleaned = cleaned.drop_duplicates()
    duplicate_removed = before_rows - len(cleaned)

    date_col = schema.get("date_col")
    if date_col:
        cleaned[date_col] = pd.to_datetime(cleaned[date_col], errors="coerce")
        cleaned = cleaned.dropna(subset=[date_col])
        cleaned = cleaned.sort_values(by=date_col)

    for col in schema.get("numeric_cols", []):
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")
        median = cleaned[col].median()
        fill_value = float(median) if pd.notna(median) else 0.0
        cleaned[col] = cleaned[col].fillna(fill_value)

    for col in schema.get("category_cols", []):
        cleaned[col] = cleaned[col].fillna("Unknown").astype(str)

    cleaned = cleaned.reset_index(drop=True)

    clean_stats = {
        "rows_before": before_rows,
        "rows_after": len(cleaned),
        "duplicates_removed": duplicate_removed,
        "null_cells_after_cleaning": int(cleaned.isna().sum().sum()),
    }
    return cleaned, clean_stats


def load_and_clean_csv(uploaded_file: Any) -> tuple[pd.DataFrame, dict[str, Any], dict[str, Any]]:
    """Read Streamlit uploaded file and return cleaned dataframe with schema+stats."""
    file_name = getattr(uploaded_file, "name", "uploaded.csv")

    try:
        file_bytes = uploaded_file.getvalue()
        raw_df = _read_csv_with_fallback(file_bytes, file_name)
    except DataCleaningError:
        raise
    except Exception as exc:
        raise DataCleaningError(f"读取 CSV 失败: {file_name}. 错误: {exc}") from exc

    if raw_df.empty:
        raise DataCleaningError(f"CSV 文件为空: {file_name}")

    schema = detect_schema(raw_df)
    if not schema.get("primary_numeric_col"):
        raise DataCleaningError(
            f"未识别到可用数值列: {file_name}. 请确保至少有一列可转换为数字。"
        )

    cleaned_df, stats = clean_dataframe(raw_df, schema)
    return cleaned_df, schema, stats
