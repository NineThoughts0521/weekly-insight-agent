from __future__ import annotations

from datetime import datetime
from typing import Any

import streamlit as st

from src.data_cleaning import DataCleaningError, load_and_clean_csv
from src.metrics import build_top_categories_figure, build_trend_figure, calculate_metrics
from src.report_generator import ReportGenerationError, generate_weekly_report
from src.utils import save_markdown, validate_metrics_consistency


st.set_page_config(page_title="AI 周报生成器", layout="wide")
st.title("AI 周报生成器")
st.caption("CSV -> 指标分析 -> LLM 总结 -> Markdown 导出")

uploaded_files = st.file_uploader(
    "上传 1-3 个 CSV 文件",
    type=["csv"],
    accept_multiple_files=True,
    help="建议包含日期列、数值列、分类列，以获得更完整的分析结果。",
)

if uploaded_files and len(uploaded_files) > 3:
    st.error("最多上传 3 个 CSV 文件。")
    st.stop()

if not uploaded_files:
    st.info("请先上传 CSV 文件开始分析。")
    st.stop()

processed_datasets: list[dict[str, Any]] = []
metrics_list: list[dict[str, Any]] = []

for f in uploaded_files:
    with st.spinner(f"正在处理 {f.name} ..."):
        try:
            cleaned_df, schema, clean_stats = load_and_clean_csv(f)
            metrics = calculate_metrics(cleaned_df, schema, f.name)

            processed_datasets.append(
                {
                    "name": f.name,
                    "cleaned_df": cleaned_df,
                    "schema": schema,
                    "clean_stats": clean_stats,
                }
            )
            metrics_list.append(metrics)
        except DataCleaningError as exc:
            st.error(str(exc))
        except Exception as exc:
            st.error(f"处理文件 {f.name} 时出现未预期错误: {exc}")

if not metrics_list:
    st.stop()

st.subheader("阶段 1-2：数据处理与指标分析")

for ds, metrics in zip(processed_datasets, metrics_list):
    st.markdown(f"### 数据集：{ds['name']}")
    col1, col2 = st.columns(2)

    with col1:
        st.write("**识别字段**")
        st.json(ds["schema"])
        st.write("**清洗统计**")
        st.json(ds["clean_stats"])

    with col2:
        st.write("**核心指标**")
        st.metric("总量", f"{metrics['total']:.2f}")

        mom = metrics["period_change"]
        if mom.get("change_pct") is not None:
            st.metric("环比变化", f"{mom['change_pct']:.2f}%", delta=f"{mom['change_abs']:.2f}")
        else:
            st.caption("环比变化：数据不足")

        st.write(f"异常点数量：{len(metrics.get('anomalies', []))}")

    trend_fig = build_trend_figure(ds["cleaned_df"], ds["schema"], ds["name"])
    st.plotly_chart(trend_fig, use_container_width=True)

    top_fig = build_top_categories_figure(metrics)
    if top_fig:
        st.plotly_chart(top_fig, use_container_width=True)

    st.write("异常点明细")
    anomalies = metrics.get("anomalies", [])
    if anomalies:
        st.dataframe(anomalies, use_container_width=True)
    else:
        st.caption("未检测到明显异常波动点（|z-score| >= 2）。")

metrics_payload = {
    "generated_at": datetime.now().isoformat(timespec="seconds"),
    "datasets": metrics_list,
}

consistency_issues = validate_metrics_consistency(metrics_payload)
st.subheader("阶段 4：结果校验")
if consistency_issues:
    st.warning("发现潜在一致性问题：")
    for issue in consistency_issues:
        st.write(f"- {issue}")
else:
    st.success("数值一致性检查通过。")

st.subheader("阶段 3：LLM 文案生成")

if "report_markdown" not in st.session_state:
    st.session_state.report_markdown = ""

if st.button("生成周报", type="primary"):
    with st.spinner("正在调用 LLM 生成周报..."):
        try:
            st.session_state.report_markdown = generate_weekly_report(metrics_payload, consistency_issues)
            st.success("周报生成成功。")
        except ReportGenerationError as exc:
            st.error(str(exc))

if st.session_state.report_markdown:
    st.markdown("### 周报预览")
    st.markdown(st.session_state.report_markdown)

    if st.button("导出 Markdown 到 outputs/weekly_report.md"):
        output_path = save_markdown(st.session_state.report_markdown)
        st.success(f"导出完成：{output_path}")
