from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def _calc_period_change(df: pd.DataFrame, date_col: str | None, metric_col: str) -> dict[str, Any]:
    """Compare latest two periods (weekly if date exists, otherwise split by order)."""
    if date_col and df[date_col].notna().any():
        ts = df.set_index(date_col)[metric_col].resample("W").sum()
        ts = ts[ts.notna()]
        if len(ts) >= 2:
            prev_val = float(ts.iloc[-2])
            curr_val = float(ts.iloc[-1])
            pct = ((curr_val - prev_val) / prev_val * 100.0) if prev_val != 0 else None
            return {
                "mode": "weekly",
                "previous_period": str(ts.index[-2].date()),
                "current_period": str(ts.index[-1].date()),
                "previous_period_value": prev_val,
                "current_period_value": curr_val,
                "change_abs": curr_val - prev_val,
                "change_pct": pct,
            }

    if len(df) >= 2:
        split_idx = max(1, len(df) // 2)
        prev_val = float(df.iloc[:split_idx][metric_col].sum())
        curr_val = float(df.iloc[split_idx:][metric_col].sum())
        pct = ((curr_val - prev_val) / prev_val * 100.0) if prev_val != 0 else None
        return {
            "mode": "last_two_batches",
            "previous_period": f"rows[1:{split_idx}]",
            "current_period": f"rows[{split_idx + 1}:{len(df)}]",
            "previous_period_value": prev_val,
            "current_period_value": curr_val,
            "change_abs": curr_val - prev_val,
            "change_pct": pct,
        }

    return {
        "mode": "not_enough_data",
        "previous_period": None,
        "current_period": None,
        "previous_period_value": None,
        "current_period_value": None,
        "change_abs": None,
        "change_pct": None,
    }


def _top_categories(df: pd.DataFrame, category_col: str | None, metric_col: str, top_n: int = 5) -> list[dict[str, Any]]:
    if not category_col:
        return []

    grouped = (
        df.groupby(category_col, dropna=False)[metric_col]
        .sum()
        .sort_values(ascending=False)
        .head(top_n)
        .reset_index()
    )
    grouped.columns = ["category", "value"]
    return grouped.to_dict(orient="records")


def _detect_anomalies(df: pd.DataFrame, date_col: str | None, metric_col: str) -> list[dict[str, Any]]:
    if date_col and df[date_col].notna().any():
        series = df.set_index(date_col)[metric_col].resample("D").sum().dropna()
        if len(series) < 5:
            return []

        mean = series.mean()
        std = series.std()
        if std == 0 or pd.isna(std):
            return []

        z_scores = (series - mean) / std
        anomaly_series = series[z_scores.abs() >= 2]
        return [
            {
                "point": str(idx.date()),
                "value": float(val),
                "z_score": float(z_scores.loc[idx]),
            }
            for idx, val in anomaly_series.items()
        ]

    values = df[metric_col]
    if len(values) < 5:
        return []

    std = values.std()
    if std == 0 or pd.isna(std):
        return []

    mean = values.mean()
    z = (values - mean) / std
    anomalies = df[z.abs() >= 2]
    return [
        {
            "point": f"row_{idx + 1}",
            "value": float(row[metric_col]),
            "z_score": float(z.loc[idx]),
        }
        for idx, row in anomalies.iterrows()
    ]


def calculate_metrics(df: pd.DataFrame, schema: dict[str, Any], dataset_name: str) -> dict[str, Any]:
    """Generate required KPIs for one dataset."""
    metric_col = schema["primary_numeric_col"]
    date_col = schema.get("date_col")
    category_col = schema.get("primary_category_col")

    total = float(df[metric_col].sum())
    period_change = _calc_period_change(df, date_col, metric_col)
    top_cats = _top_categories(df, category_col, metric_col, top_n=5)
    anomalies = _detect_anomalies(df, date_col, metric_col)

    return {
        "dataset": dataset_name,
        "row_count": int(len(df)),
        "date_col": date_col,
        "metric_col": metric_col,
        "category_col": category_col,
        "total": total,
        "period_change": period_change,
        "top_categories": top_cats,
        "anomalies": anomalies,
    }


def build_trend_figure(df: pd.DataFrame, schema: dict[str, Any], dataset_name: str) -> go.Figure:
    """Create a line chart if date exists; otherwise histogram."""
    metric_col = schema["primary_numeric_col"]
    date_col = schema.get("date_col")

    if date_col:
        trend = df.set_index(date_col)[metric_col].resample("D").sum().reset_index()
        fig = px.line(
            trend,
            x=date_col,
            y=metric_col,
            title=f"{dataset_name} - Daily Trend",
            markers=True,
        )
        fig.update_layout(margin=dict(l=20, r=20, t=50, b=20))
        return fig

    fig = px.histogram(df, x=metric_col, nbins=20, title=f"{dataset_name} - Distribution")
    fig.update_layout(margin=dict(l=20, r=20, t=50, b=20))
    return fig


def build_top_categories_figure(metrics: dict[str, Any]) -> go.Figure | None:
    """Build bar chart for top categories."""
    top_items = metrics.get("top_categories", [])
    if not top_items:
        return None

    top_df = pd.DataFrame(top_items)
    fig = px.bar(top_df, x="category", y="value", title=f"{metrics['dataset']} - Top Categories")
    fig.update_layout(margin=dict(l=20, r=20, t=50, b=20))
    return fig
