# powerbi-agent-kit

[English](README.md) | 简体中文

**跨平台 Power BI 工程工具链与 AI Agent 技能包**：无需安装 Power BI Desktop，即可在 macOS/Linux 上拆解审计 `.pbix`、对 PBIP（`TMDL` + `PBIR`）执行确定性静态质量门禁，并通过 SSH 远程驱动 Windows Power BI Desktop 完成实时 DAX 对账与逐页截图验收。

## 解决什么痛点

AI 编程智能体大多运行在 macOS/Linux，而 Power BI Desktop 仅支持 Windows。在企业落地时通常会撞上三堵墙：

1. **`.pbix` 是黑盒压缩包**：Agent 无法直接读取页面视觉绑定、Power Query M 数据源或 DAX 度量值。
2. **手改 PBIP 极易静默出错**：直接编辑 `TMDL` 或 `PBIR` JSON 容易出现视觉绑定悬空、度量值缺 `formatString`、裸 `/` 除法未防零，或 M 分区遗留本地路径/凭据。
3. **Windows SSH Session 0 隔离**：通过 SSH 远程启动 Power BI Desktop 默认落在无界面的 Session 0（截屏全黑），且连接本地 Analysis Services 引擎（`msmdsrv.exe`）需要动态探测端口。

`powerbi-agent-kit` 将这三环打通为一套轻量级工具链。

## 安装

```bash
# 核心 CLI（纯 Python 标准库：PBIP 门禁 + .pbix 布局拆解）
pip install git+https://github.com/ryangucheng2022-sudo/powerbi-agent-kit.git

# 完整 .pbix DataModel 提取（Power Query M、DAX、模型关系，依赖 pbixray）
pip install "powerbi-agent-kit[pbix] @ git+https://github.com/ryangucheng2022-sudo/powerbi-agent-kit.git"
```

## 快速开始

### 1. PBIP 确定性静态门禁（`pbi-kit gate`）

```bash
pbi-kit gate examples/sample-sales-pbip

# 可选：加载企业自定义数仓规范、校验自定义主题、将 warning 视为失败
pbi-kit gate examples/sample-sales-pbip \
  --rules-file examples/custom-rules.example.json \
  --require-custom-theme \
  --fail-on-warning
```

输出结构化 JSON 裁决（通过退出码 `0`，失败退出码 `2`）。

### 2. 无桌面拆解 `.pbix`（`pbi-kit inspect`）

```bash
# 纯标准库模式：提取页面、视觉对象、字段绑定与筛选器
pbi-kit inspect --pbix report.pbix --out-dir ./audit_out --layout-only

# 完整模型模式（需安装 [pbix] 可选依赖）
pbi-kit inspect --pbix report.pbix --out-dir ./audit_out
```

### 3. 精准定位 PBIP 行号与页面（`pbi-kit map`）

```bash
# 增量修改前先查表、度量值精确行号与页面视觉数量，避免盲读全库
pbi-kit map examples/sample-sales-pbip --filter Revenue
```

输出 `report_structure.md`、`data_source_audit.json`（自动识别 `SQL_SERVER` / `MANUAL_SHAREPOINT_OR_FILE` / `HYBRID_SQL_AND_MANUAL` / `INLINE_OR_CALCULATED`）与 `model_summary.md`。

### 4. Power BI Desktop 实时对账与截图验收（`pbi-kit capture` & `pbi-kit dax`）

**Windows 用户原生开箱即用**（无需配置 SSH 或 Git Bash），**macOS/Linux 用户可通过 `--ssh-host` / `WIN_PBI_HOST` 远程驱动 Windows**：

```bash
# Windows 本机原生运行（零 SSH / 零 Bash 依赖）
pbi-kit capture .\examples\sample-sales-pbip --pages 1 --out .\screenshots\overview.png
pbi-kit dax "EVALUATE ROW(\"Revenue\", [Total Revenue])" --expected-table FactSales

# macOS / Linux 通过 SSH 远程驱动 Windows
export WIN_PBI_HOST=your-windows-ssh-host
pbi-kit capture ./examples/sample-sales-pbip --pages 1 --out ./screenshots/overview.png
pbi-kit dax 'EVALUATE ROW("Revenue", [Total Revenue])' --expected-table FactSales
```

## 内置质量门禁规则

| 规则 | 级别 | 范围 | 检查内容 |
|---|---|---|---|
| `PBI-M00` | error | TMDL | 检查 `definition/tables` 目录是否存在 |
| `PBI-M01` | error / warning | TMDL | 度量值必须包含 `formatString:`（error）与 `///` 说明注释（warning） |
| `PBI-M02` | warning | TMDL | 检查 `relationships.tmdl` 中的双向筛选（`bothDirections`） |
| `PBI-M03` | warning | TMDL | 检测未使用 `DIVIDE()` 的裸 `/` 除法 |
| `PBI-M04` | warning | TMDL | 数值型 Key/ID/Code/Year 列未设置 `summarizeBy: none` |
| `PBI-M05` | warning | TMDL | 检测 `FILTER(ALL(...))` 全表扫描反模式 |
| `PBI-D01` | error | M 分区 | 拦截 SQL 写操作与 DDL（`INSERT`/`UPDATE`/`DELETE`/`DROP`/`ALTER`/`TRUNCATE`） |
| `PBI-S01` | error / warning | M 分区 | 检测明文凭据（`Password=`/`Pwd=`/`Bearer`）与硬编码本机路径 |
| `PBI-R01` | error | PBIR | 校验所有视觉对象字段绑定（`Column`/`Measure`）在 TMDL 中真实存在 |
| `PBI-R02` | error | PBIR | 校验 `pages.json` 的 `pageOrder` 均存在对应 `page.json` |
| `PBI-R03` | warning | PBIR | 校验 `report.json` 是否注册 `customTheme`（通过 `--require-custom-theme` 开启） |
| `PBI-R04` | warning | PBIR | 单页视觉对象数量超过 `--max-visuals-per-page`（默认 `15`） |
| `PBI-R05` | warning | PBIR | 单页画布切片器超过 `--max-slicers-per-page`（默认 `3`） |
| `PBI-R06` | warning | PBIR | 页面名残留 `demo`/`backup`/`temp` 或含不可见对齐字符（`\u200e`） |
| `PBI-C01`+ | 可配置 | M 分区 | 通过 `--rules-file` 注入废弃表与正则规范检查 |

## 设计与建模规范

- [docs/report-design-and-ibcs.md](docs/report-design-and-ibcs.md) — 3-30-300 布局、IBCS 偏差表达、SaaS 视觉层次与反模式红线
- [docs/modeling-and-dax-standards.md](docs/modeling-and-dax-standards.md) — 星型模型、元数据治理与 DAX 性能铁律
- [examples/saas-clean-theme.json](examples/saas-clean-theme.json) — 通用中性 SaaS 主题模板（`#F8FAFC` 冷灰画布 + 圆角白卡）

## 测试

```bash
python3 -m unittest discover -s tests -v
```

## 许可证

MIT — 见 [LICENSE](LICENSE)。
