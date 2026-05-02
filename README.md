# AI 周报生成器（CSV -> 指标分析 -> LLM 总结 -> Markdown）

一个面向个人开发者的可运行 MVP：上传 1-3 个 CSV，自动完成数据清洗、指标分析、周报生成并导出 Markdown。

本项目强调 **AI/Agent 多阶段流程** 的可演示性：
1. 数据处理
2. 指标分析
3. 文案生成
4. 结果校验

---

## 项目简介

你可以把流量、用户、工时、营收等 CSV 数据直接上传到页面，系统会自动：
- 识别字段（日期/数值/分类）
- 清洗数据（空值、重复、日期解析）
- 计算核心指标（总量、环比、Top N、异常点）
- 调用 LLM 生成结构化周报
- 一键导出 `outputs/weekly_report.md`

适合用于：
- 个人项目周复盘
- Side Project 运营追踪
- 展示 AI 数据工作流能力

---

## 功能清单（MVP）

- 支持上传 1-3 个 CSV 文件
- 自动字段识别与基础清洗
- 自动指标分析：
  - 总量
  - 环比（最近两周或最近两期）
  - Top N 分类项
  - 异常波动点（z-score 简单规则）
- LLM 结构化周报生成：
  - 本周概览
  - 关键变化
  - 风险点
  - 下周建议
- 导出 Markdown 到 `outputs/weekly_report.md`
- 页面展示图表 + 文本结果

---

## 技术栈

- Python 3.11+
- Streamlit
- Pandas
- Plotly
- OpenAI Python SDK（用于调用 OpenAI 及 OpenAI 兼容接口）
- python-dotenv

---

## 项目结构

```text
weekly-insight-agent/
├─ app.py
├─ src/
│  ├─ data_cleaning.py
│  ├─ metrics.py
│  ├─ report_generator.py
│  └─ utils.py
├─ sample_data/
│  ├─ traffic_metrics.csv
│  ├─ worklog_metrics.csv
│  └─ saas_kpi_metrics.csv
├─ outputs/
├─ .env.example
├─ requirements.txt
└─ README.md
```

---

## 安装步骤

### 1) 创建并激活虚拟环境（Windows PowerShell）

```powershell
cd F:\Projects\weekly-insight-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 2) 安装依赖

```powershell
python -m pip install -r requirements.txt
```

### 3) 配置环境变量

```powershell
Copy-Item .env.example .env
```

然后编辑 `.env`，选择一种 LLM 提供方配置（见下文）。

---

## LLM 配置（支持“自由 API”）

项目支持 3 种模式，通过 `LLM_PROVIDER` 切换。

### 方案 A：OpenAI（官方）

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-4.1-mini
# OPENAI_BASE_URL=
```

### 方案 B：OpenAI 兼容 API（自由 API）

适用于 OpenRouter、硅基流动、DeepSeek API、以及其他兼容 `/v1/chat/completions` 的服务。

```env
LLM_PROVIDER=openai_compatible
LLM_BASE_URL=https://your-endpoint/v1
LLM_API_KEY=your_api_key
LLM_MODEL=your_model_name
```

### 方案 C：Ollama 本地模型（可离线/低成本）

```env
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434/v1
OLLAMA_MODEL=qwen2.5:7b
OLLAMA_API_KEY=ollama
```

> 说明：`ollama` 模式通常不需要真实云端 API Key。

---

## 启动命令

```powershell
streamlit run app.py
```

启动后在浏览器打开终端输出的本地地址（通常是 `http://localhost:8501`）。

---

## 示例数据说明

`sample_data/` 提供 3 份演示 CSV：

- `traffic_metrics.csv`：流量、注册、收入（按渠道）
- `worklog_metrics.csv`：工时、成本、任务数（按项目类型）
- `saas_kpi_metrics.csv`：用户数、流失、MRR（按来源）

可任选 1-3 份上传测试。

---

## 演示流程（3-5 步）

1. 启动应用并上传 1-3 份 CSV。
2. 查看字段识别结果与清洗统计。
3. 查看核心指标与图表（趋势、Top 分类、异常点）。
4. 点击“生成周报”获取结构化 Markdown 文案。
5. 点击“导出 Markdown”，输出到 `outputs/weekly_report.md`。

---

## 多阶段流程（Agent Workflow）

### 阶段 1：数据处理
- 自动识别日期列、数值列、分类列
- 去重、空值填充、日期解析与排序

### 阶段 2：指标分析
- 计算总量
- 计算环比（优先按周聚合）
- 统计 Top N 分类项
- 检测异常波动点（z-score）

### 阶段 3：文案生成
- 将结构化指标 JSON 输入到 LLM
- 生成固定结构的中文周报

### 阶段 4：结果校验
- 执行数值一致性检查（例如 Top 分类汇总是否异常）
- 在界面展示校验告警，辅助人工复核

---

## 常见问题

### 1) 报错“缺少 API Key”
请检查 `.env` 是否正确配置，并确认 `LLM_PROVIDER` 与对应变量匹配。

### 2) CSV 上传后提示格式异常
请确认至少有一列可转换为数值；建议包含日期列以获得更准确的趋势与环比分析。

### 3) 使用兼容 API 失败
请确认：
- `LLM_BASE_URL` 结尾是否为 `/v1`
- 模型名是否可用
- Key 是否有权限访问该模型

---

## 后续可扩展点

- 更高级异常检测（IQR / STL / 季节性）
- 多模板报告（增长、产品、技术、运营）
- 历史报告归档与周对周对比
- 数据源扩展（Notion / Google Sheets / DB）
- 定时任务与消息推送（每周自动生成）

---

## License

仅用于学习与个人项目演示。
