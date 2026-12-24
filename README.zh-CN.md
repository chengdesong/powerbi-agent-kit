# powerbi-agent-kit

[![CI](https://github.com/chengdesong/powerbi-agent-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/chengdesong/powerbi-agent-kit/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/chengdesong/powerbi-agent-kit)](https://github.com/chengdesong/powerbi-agent-kit/releases)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[English](README.md) | [简体中文](README.zh-CN.md)

**全生命周期 Power BI CLI 工具集与 AI Agent 技能** —— 同时支持 **Windows 原生运行** 与 **macOS / Linux 跨平台使用**（可选 Windows SSH 桥接）。
无需打开 Desktop 即可逆向拆解 `.pbix` 工作簿；按 IBCS 与星型模型规范开发并索引 **PBIP（`TMDL` + `PBIR`）** 工程；内置 14+ 确定性 CI 质量门禁规则；并可自动化执行实时 DAX 对账与多页截图验收。

---

## 核心能力全景（5 大支柱）

| 能力模块 | 入口命令 / 文档 | 系统支持 | 解决什么问题 |
| :--- | :--- | :--- | :--- |
| **1. `.pbix` 逆向拆解与血缘审计** | `pbi-kit inspect` | Windows / macOS / Linux | 无需 Power BI Desktop 即可解包 `.pbix`：提取页面、视觉对象、字段绑定与筛选器，并支持通过 `pbixray` 提取 DataModel 表结构、DAX 度量值、表关系与 Power Query M 数据源分类（`warehouse` / `excel` / `sharepoint` / `other`）。 |
| **2. PBIP 开发工作流与精确索引** | `pbi-kit map` + [`SKILL.md`](SKILL.md) + [`templates/report-spec-template.md`](templates/report-spec-template.md) | Windows / macOS / Linux | 提供 4 种工程模式（`CREATE` / `ENHANCE` / `MIGRATE` / `REPAIR`）与精确到行号的 TMDL 表/度量值、PBIR 页面/视觉对象 JSON 索引，让开发者和 AI Agent 无需通读整个工程即可精准修改。 |
| **3. 可落地的视觉设计与建模规范** | [`docs/report-design-and-ibcs.md`](docs/report-design-and-ibcs.md)、[`docs/modeling-and-dax-standards.md`](docs/modeling-and-dax-standards.md)、[`examples/saas-clean-theme.json`](examples/saas-clean-theme.json) | 全平台 | 沉淀 IBCS 语义规范与 3-30-300 信息层级、星型模型与 DAX 最佳实践、TMDL/PBIR 语法速查、DAX vs SQL 对账常见陷阱，并附带开箱即用的中立 SaaS 干净主题 JSON。 |
| **4. 确定性质量门禁（CI 就绪）** | `pbi-kit gate` | Windows / macOS / Linux | 内置 14+ 条 `PBI-*` 规则，覆盖建模规范（`M00–M05`）、SQL 写入/DDL 与明文凭据安全（`D01`、`S01`）、PBIR 引用完整性与视觉密度（`R01–R06`），并支持通过 `--rules-file` 插入自定义规则（`PBI-C01`+）。 |
| **5. Desktop 实时对账与截图验收（G2–G4）** | `pbi-kit dax`、`pbi-kit capture` | **Windows 原生** 或 macOS/Linux → Windows SSH | 直接向 Power BI Desktop 本地 SSAS 分析服务端口（`msmdsrv.exe`）执行 DAX 查询并与 SQL 真值核对，同时自动启动 PBIP 并逐页截图存档。 |

---

## 双模式架构与 G1–G4 四层验收流水线

```text
  模式 A：Windows 原生运行（无需 SSH）
  ┌────────────────────────────────────────────────────────────────────────────┐
  │ pbi-kit inspect / map / gate   ──►   pbi-kit dax / capture (PowerShell)    │
  │ (本地 PBIP / .pbix)                  ──► 本地 Power BI Desktop 与 msmdsrv  │
  └────────────────────────────────────────────────────────────────────────────┘

  模式 B：macOS / Linux + Windows 主机（SSH 桥接）
  ┌──────────────────────────────────┐       SSH        ┌──────────────────────┐
  │ 本地 CLI + AI Agent (macOS/Linux) │ ───────────────► │ Windows 主机         │
  │ - pbi-kit inspect / map / gate   │ --ssh-host /     │ - Power BI Desktop   │
  │ - 编辑 TMDL / PBIR / 主题 JSON    │ WIN_PBI_HOST     │ - msmdsrv.exe (SSAS) │
  └──────────────────────────────────┘                  └──────────────────────┘

  四层质量验收流水线（定义于 SKILL.md）
  [G1 静态门禁] ──► [G2 实时 DAX 真值核对] ──► [G3 视觉布局截图验收] ──► [G4 交付状态定级]
   pbi-kit gate      pbi-kit dax 对比 SQL      pbi-kit capture (PNG)      FULL_PASS /
                                                                         CONDITIONAL_PASS /
                                                                         STATIC_ONLY / FAILED
```

---

## 安装

### 方式一：复制给 AI 助手自动安装（最省事）

直接把下面这段话发给 **Claude Code / Cursor / Codex / Antigravity**：

```text
请帮我安装并配置 powerbi-agent-kit（仓库：https://github.com/chengdesong/powerbi-agent-kit）：
1. 运行 `pip install "powerbi-agent-kit[pbix] @ git+https://github.com/chengdesong/powerbi-agent-kit.git"` 并用 `pbi-kit --version` 验证安装成功（若 Windows 下 `Scripts` 未加入 PATH，可用 `python -m pbi_kit --version`）。
2. 把该仓库的 `SKILL.md`、`docs/`、`templates/` 与 `examples/saas-clean-theme.json` 单独配置为一个 Power BI 技能（如已有自定义 Power BI 技能请勿覆盖）。
3. 检查我当前操作系统（Windows 还是 macOS/Linux）及 `WIN_PBI_HOST`：Windows 本机保持 `WIN_PBI_HOST` 未设置即可原生运行 `pbi-kit dax` / `capture`；macOS/Linux 则提示我如何配置 `--ssh-host`。
```

### 方式二：一行命令手动安装

- **完整版（推荐）**：能完整拆解 `.pbix` 里的数据表、DAX 公式和 Power Query 取数脚本，同时包含全部 PBIP 开发、检查与验收功能：

```bash
pip install "powerbi-agent-kit[pbix] @ git+https://github.com/chengdesong/powerbi-agent-kit.git"
```

- **轻量版（零额外依赖）**：如果你只做 PBIP 检查/开发，或只需要看 `.pbix` 页面结构（`--layout-only`），不装 `pbixray` 也能用：

```bash
pip install git+https://github.com/chengdesong/powerbi-agent-kit.git
```

### 方式三：下载完整仓库（含规范文档、模板、示例工程与 `SKILL.md`）

```bash
git clone https://github.com/chengdesong/powerbi-agent-kit.git
cd powerbi-agent-kit
pip install ".[pbix]"   # 完整版（若只需轻量版，改为 pip install .）
```

**确认安装成功**：

```bash
pbi-kit --version
# Windows 下若 Python 的 Scripts 目录不在用户 PATH 中，可改用：
python -m pbi_kit --version
```

**环境要求（大白话）**：
- 电脑装有 **Python 3.10 或更高版本**（Windows / macOS / Linux 均可）。
- 拆解 `.pbix`、索引和体检 PBIP **不需要** Power BI Desktop；只有执行自动 DAX 对账（`pbi-kit dax`）和自动截图（`pbi-kit capture`）时，才需要 Windows 端装有 Power BI Desktop（Windows 本地直接运行，或从 macOS/Linux 通过 SSH 连接）。
- **Windows 本机提示**：请保持 `WIN_PBI_HOST` 环境变量未设置，否则即使在 Windows 本机也会被强制切到 SSH 模式。

---

## 端到端快速上手

### 1. 逆向拆解 `.pbix`（`pbi-kit inspect`）

在 Windows、macOS 或 Linux 上无需打开 Power BI Desktop 即可拆解 `.pbix`：

```bash
# 零依赖提取页面布局、筛选器与视觉字段绑定
pbi-kit inspect --pbix path/to/workbook.pbix --out-dir ./inspect_out --layout-only

# 完整提取（页面布局 + DataModel 表、DAX 度量值、表关系、Power Query M 数据源血缘）
pbi-kit inspect --pbix path/to/workbook.pbix --out-dir ./inspect_out
# 可选：用正则高亮 M 脚本中的数仓表名
pbi-kit inspect --pbix path/to/workbook.pbix --out-dir ./inspect_out --table-pattern '\b(?:FACT|DIM|DM|DW)_[A-Z0-9_]+\b'
```

输出到 `--out-dir` 目录的文件：
- `report_structure.md` 与 `report_structure.json`：页面结构、视觉对象类型、字段绑定与筛选器。
- `pbix_data_model.md` 与 `pbix_data_model.json`（安装 `pbixray` 且未传 `--layout-only` 时生成）：表清单、表关系、DAX 度量值，以及 Power Query M 数据源分类（`warehouse`、`excel`、`sharepoint`、`other`）。

### 2. 修改前先索引 PBIP 工程（`pbi-kit map`）

在修改 TMDL 或 PBIR 前，生成精确到行号的结构索引：

```bash
# 紧凑工程概览（省略完整度量值列表）
pbi-kit map examples/sample-sales-pbip --summary

# 按关键词过滤表、度量值或页面
pbi-kit map examples/sample-sales-pbip --filter "Revenue"
```

示例输出（`pbi-kit map examples/sample-sales-pbip --summary`）：

```json
{
  "project_dir": "examples/sample-sales-pbip",
  "table_count": 2,
  "relationship_count": 1,
  "measure_count": 3,
  "page_count": 1,
  "tables": [
    { "table": "DimDate", "file": "Sales.SemanticModel/definition/tables/DimDate.tmdl", "line": 1 },
    { "table": "FactSales", "file": "Sales.SemanticModel/definition/tables/FactSales.tmdl", "line": 1 }
  ],
  "pages": [
    {
      "page_id": "overview",
      "display_name": "Sales Overview",
      "visual_count": 1,
      "path": "Sales.Report/definition/pages/overview/page.json"
    }
  ],
  "summary_only": true
}
```

### 3. 运行确定性质量门禁（`pbi-kit gate`）

在本地或 CI 中检查 TMDL 语义模型、Power Query M 安全性与 PBIR 报表结构：

```bash
# 严格 CI 模式（发现错误或告警即返回退出码 2）
pbi-kit gate examples/sample-sales-pbip --fail-on-warning

# 启用团队自定义规则、自定义主题检查与页面视觉/切片器数量上限
pbi-kit gate path/to/MyProject \
  --rules-file examples/custom-rules.example.json \
  --require-custom-theme \
  --max-visuals-per-page 15 \
  --max-slicers-per-page 3 \
  --fail-on-warning
```

示例输出（`PASS` 返回退出码 `0`，`FAIL` 返回退出码 `2`）：

```json
{
  "status": "PASS",
  "project_root": "examples/sample-sales-pbip",
  "tables_checked": 2,
  "visuals_checked": 1,
  "error_count": 0,
  "warning_count": 0,
  "findings": []
}
```

### 4. 自动化 DAX 对账与截图验收（`pbi-kit dax` & `pbi-kit capture`）

**Windows 原生运行（无需配置 SSH）：**

```powershell
# 直接向当前打开的 Power BI Desktop 实例执行 DAX 查询
pbi-kit dax 'EVALUATE ROW("Rev", [Total Revenue])' --expected-table FactSales

# 启动 PBIP 并自动截取报告页面截图
pbi-kit capture .\examples\sample-sales-pbip --pages 1 --out .\verify.png
```

**macOS / Linux 运行（通过 SSH 连接 Windows 主机）：**

```bash
# 方式 A：显式传入 --ssh-host
pbi-kit dax 'EVALUATE ROW("Rev", [Total Revenue])' --expected-table FactSales --ssh-host win-pbi
pbi-kit capture /path/to/MyProject --pages 3 --out ./screenshots --ssh-host win-pbi

# 方式 B：在 Shell 中预设 WIN_PBI_HOST
export WIN_PBI_HOST=win-pbi
pbi-kit dax 'EVALUATE ROW("Rev", [Total Revenue])'
pbi-kit capture /path/to/MyProject --pages 2 --out ./screenshots
```

> **提示**：
> - 运行 `pbi-kit dax` 前，需先在 Power BI Desktop 中打开目标 PBIP（使本地存在活跃的 `msmdsrv.exe` 端口）；`pbi-kit capture` 会自动启动 Desktop。
> - 当 Windows 同时打开多个 Power BI Desktop 窗口时，可通过 `--expected-table` 精确匹配目标模型。
> - `--pages 1` 时 `--out` 为单个 PNG 文件路径；`--pages N`（`N > 1`）时会在 `--out` 目录下生成 `page_01.png` ... `page_0N.png`。

---

## 内置质量门禁规则一览（`pbi-kit gate`）

| 规则编号 | 类别 | 级别 | 检查内容 |
| :--- | :--- | :--- | :--- |
| `PBI-P01` | 结构 | `error` | 校验 `.pbip`、`definition.pbir`、`definition.pbism`、相对 `/` 路径、`resourcePackages` 与 TMDL 结构锚点。 |
| `PBI-P02` | 完整性 | `error` | 拦截 OS 垃圾文件（`.DS_Store`、`._*`）、UTF-8 BOM、NUL 字节、空文件及损坏或双重序列化 JSON。 |
| `PBI-M00` | 建模 | `error` | 校验语义模型 `definition/tables` 目录是否存在且包含 `.tmdl` 文件。 |
| `PBI-M01` | 建模 | `error` / `warning` | 每个 TMDL `measure` 必须声明 `formatString`（`error`），多行度量值不得为空（`warning`）。 |
| `PBI-M02` | 建模 | `warning` | 检测双向筛选关系（`crossFilteringBehavior: bothDirections`）。 |
| `PBI-M03` | 建模 | `warning` | 检测 DAX 度量值中直接使用 `/` 而未使用 `DIVIDE()`。 |
| `PBI-M04` | 建模 | `warning` | 数值型 `Key` / `ID` / `Year` 列缺少 `summarizeBy: none`。 |
| `PBI-M05` | 建模 | `warning` | 检测 DAX 中 `FILTER(ALL(...))` 全表扫描反模式。 |
| `PBI-D01` | 安全 | `error` | 拦截 M 分区中的写入或 DDL SQL 语句（`INSERT`、`UPDATE`、`DELETE`、`DROP`、`ALTER`、`CREATE`、`MERGE`、`TRUNCATE`、`EXEC`）。 |
| `PBI-D02` | 建模 | `error` | 拦截度量值或 UDF 中使用 DAX 保留关键字作为 `VAR` 变量名。 |
| `PBI-F01` | 建模 | `error` / `warning` | 校验 `functions.tmdl` 中的 DAX UDF（需 `compatibilityLevel >= 1702` 与 `///` 注释）。 |
| `PBI-H01`–`H03` | HTML 视觉 | `error` / `warning` | 校验 `htmlContent*` 的 `publicCustomVisuals` 注册（`H01`）、DOMPurify 安全度量值（`H02`）及 `queryState.content` 绑定（`H03`）。 |
| `PBI-S01` | 安全 | `error` / `warning` | 拦截 M 分区中的硬编码密码/密钥（`error`）或内联凭据/连接属性（`warning`）。 |
| `PBI-R01` | 报表 | `error` | 校验 PBIR 视觉对象引用的 `Column` / `Measure` 是否存在于对应模型表中。 |
| `PBI-R02` | 报表 | `error` | 校验 `pages.json` 中 `pageOrder` 的每个页面均有对应的 `page.json`。 |
| `PBI-R03` | 设计 | `warning`（可选） | 开启 `--require-custom-theme` 时检查 `report.json` 是否注册 `themeCollection.customTheme`。 |
| `PBI-R04` | 设计 | `warning` | 检查单页视觉对象数量是否超过上限（`--max-visuals-per-page`，默认 `15`）。 |
| `PBI-R05` | 设计 | `warning` | 检查单页画布切片器数量是否超过上限（`--max-slicers-per-page`，默认 `3`）。 |
| `PBI-R06` | 设计 | `warning` | 检查页面名称是否残留 `demo`/`temp`/`backup` 或不可见 Unicode 字符。 |
| `PBI-C01`+ | 自定义 | 可配置 | 通过 `--rules-file` 注入团队自定义规则：已弃用表名拦截（`PBI-C01`）与自定义正则检查（`PBI-C99` 或自定义 `id`）。 |

---

## 设计规范、知识库与 AI Agent 技能生态

`powerbi-agent-kit` 将确定性 CLI 工具与可直接落地的工程规范、AI Agent 编排剧本配套提供：

| 资产路径 | 用途说明 |
| :--- | :--- |
| [`SKILL.md`](SKILL.md) | AI Agent 完整编排剧本：包含 4 种开发模式（`CREATE` / `ENHANCE` / `MIGRATE` / `REPAIR`）、G1–G4 验收门禁与 4 级交付状态定级（`FULL_PASS`、`CONDITIONAL_PASS`、`STATIC_ONLY`、`FAILED`）。 |
| [`templates/report-spec-template.md`](templates/report-spec-template.md) | Spec-First 需求契约模板：在编写 TMDL/PBIR 前先对齐业务问题、数据粒度、KPI 口径、SQL 真值锚点与页面布局预算。 |
| [`docs/report-design-and-ibcs.md`](docs/report-design-and-ibcs.md) | IBCS 视觉语义规范、3-30-300 决策阅读层级、画布密度上限、图表选型与克制用色指南。 |
| [`docs/modeling-and-dax-standards.md`](docs/modeling-and-dax-standards.md) | 星型模型规范、单向筛选、基础/衍生度量值分层、`DIVIDE()` 与 `summarizeBy: none`。 |
| [`docs/tmdl-pbir-cheatsheet.md`](docs/tmdl-pbir-cheatsheet.md) | TMDL 缩进/引号与 PBIR JSON 页面/视觉对象安全编辑速查表。 |
| [`docs/dax-to-sql-pitfalls.md`](docs/dax-to-sql-pitfalls.md) | DAX 与 SQL 对账常见陷阱（`BLANK` 与 `0`、时区偏移、隐式筛选、粒度不一致）。 |
| [`examples/saas-clean-theme.json`](examples/saas-clean-theme.json) | 可直接注册到 `report.json` 的中立、IBCS 友好 SaaS 干净主题。 |
| [`examples/custom-rules.example.json`](examples/custom-rules.example.json) | `--rules-file` 示例配置（演示弃用表检查与正则规则）。 |
| [`examples/sample-sales-pbip/`](examples/sample-sales-pbip/) | 最小可运行的 PBIP 示例工程（`DimDate` + `FactSales` + `Sales Overview`），可直接通过 `pbi-kit gate --fail-on-warning`。 |

### 接入 AI 编程 Agent（Claude Code / Codex / Antigravity / Cursor）

将 [`SKILL.md`](SKILL.md)、[`docs/`](docs/) 与 [`templates/`](templates/) 复制或软链到你的 Agent 技能目录，并在环境中安装 `pbi-kit`。Agent 将自动按以下闭环工作：
1. 修改任何 TMDL/PBIR 文件前先执行 `pbi-kit map` 定位。
2. 依据 [`templates/report-spec-template.md`](templates/report-spec-template.md) 与 [`docs/report-design-and-ibcs.md`](docs/report-design-and-ibcs.md) 设计与编码。
3. 每次改动后运行 `pbi-kit gate --fail-on-warning`（G1 门禁）。
4. 在 Windows 原生或通过 `--ssh-host` 调用 `pbi-kit dax`（G2）与 `pbi-kit capture`（G3）完成实机验收。

---

## 配套可视化工作台：BI Blocks（报表积木）

`powerbi-agent-kit` 与 [**bi-blocks**](https://github.com/chengdesong/bi-blocks)（[在线 Web Playground](https://chengdesong.github.io/bi-blocks/?lang=zh)）组成互补的双仓 Power BI 开源工作流：

- **`bi-blocks`（可视化工作台与编译器）**：适合从杂乱 Excel/CSV 0→1 可视化搭建报表、套用 6 套商业模板×6 套主题，并做 16:9 真实数据离线预览。
- **`powerbi-agent-kit`（Agent 技能与真机验收套件）**：适合二进制 `.pbix` 逆向拆解、AI Agent 精确改码（`map` + `SKILL.md`）、企业级 CI 门禁（`gate`），以及 Power BI Desktop 真机 DAX 对账与多页截图验收（`dax` + `capture`）。

```bash
# 1. 用 BI Blocks 将脏表格编译为通过静态门禁的 PBIP 工程
node dist-cli/bi-blocks.mjs build sales.xlsx --out ./SalesBI --strict

# 2. 用 powerbi-agent-kit 运行企业级星型模型、DAX 与安全门禁
pbi-kit gate ./SalesBI --fail-on-warning

# 3. 执行真机 DAX 对账与多页截图验收（Windows 原生或 --ssh-host）
pbi-kit capture ./SalesBI --pages 2 --out ./verify_shots
```

---

## 适用人群

- **Windows Power BI 开发者**：用 Git 管理 PBIP 工程，借助 CI 静态门禁、IBCS 规范护栏与自动化 Desktop DAX/截图验收提升交付质量。
- **macOS / Linux BI 工程师**：在本地完成 `.pbix` 逆向拆解与 PBIP 编码/检查，仅把 Desktop 实时 DAX 与截图步骤委托给 Windows。
- **AI Agent 深度用户**：为 Claude Code、Codex、Antigravity、Cursor 提供确定性索引（`map`）、硬门禁（`gate`）与真实桌面反馈（`dax` + `capture`）。
- **BI 与数据分析团队负责人**：在 GitHub Actions 中统一落地星型模型、安全红线（`D01`/`S01`）、视觉密度与团队自定义命名规范。

---

## 运行测试

全部 38 项单元测试（覆盖 `inspect`、`map`、`gate`、`package`、`desktop`）均可完全离线运行，无需 Windows 主机或 Power BI Desktop：

```bash
python3 -m unittest discover -s tests -v
```

---

## 开源协议

[MIT](LICENSE)
