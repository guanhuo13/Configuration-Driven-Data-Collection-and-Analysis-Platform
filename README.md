# Configuration-Driven-Data-Collection-and-Analysis-Platform

一个基于配置驱动的采集-入库-分析一体化平台，目标是让任务流程从“硬编码”升级为“可视化 + 配置化 + 可追溯”。

## Demo版说明（2026-03-30）

当前仓库为可演示联调的 demo 版，已实现“采集 -> 入库 -> 分析 -> 血缘”完整链路，适合本地 Windows 直接体验。

## v1.1 优化说明（2026-04-03）

本次会话完成了分析面板相关体验与稳定性优化，详细说明见：

- 优化/demo.v1.1.md

本次重点提升：

- 分析面板导出行为升级为浏览器直接下载（导出查询结果集）
- 查询结果分页支持 10/page、50/page、100/page，默认 10/page
- 查询结果区域支持表内滚动，并保留页面窗口滚动
- 支持右键复制查询结果表头与单元格内容
- Excel 导出链路稳定性增强（依赖与异常内容防护）

- 前端演示地址：http://127.0.0.1:5173
- 后端接口文档：http://127.0.0.1:8000/docs
- 后端健康检查：http://127.0.0.1:8000/api/v1/health

本次 demo 重点能力：

- 采集页支持 URL / curl 两种输入模式，支持 API/静态/动态提取
- 入库页支持模型层设计、字段映射、迁移预览、独立运行入库节点
- 分析页支持 SQL 查询与导出、Python 单元执行
- 血缘页支持按 run / dataset / table 查询图谱

提示：demo 环境中推荐优先使用 SQLite 本地数据库验证链路（例如 `sqlite:///G:/下载存储/demo_storage.db`）。

## 当前阶段（第一部分）已完成

- 工程骨架初始化（backend/frontend/infra/configs/docs/tests）
- 统一任务配置契约（节点输入输出、依赖、参数）
- DAG 结构校验（无环、依赖存在、输入输出类型匹配）
- 分层 ID 生成规范（采集/入库/分析/工作流/运行/数据集/事件）
- 血缘事件协议与 JSONL 运行日志写入
- FastAPI 基础运行壳与两个核心接口
  - 工作流配置校验
  - 工作流干跑执行（单机异步）

## 当前阶段（第二部分）已完成

- 任务流核心执行层（单机异步调度）
- 节点状态机：waiting/ready/running/retrying/success/failed/cancelled
- 执行策略：工作流并发上限、失败策略、节点重试/超时/是否允许错误继续
- 运行时数据总线：上游输出向下游输入绑定解析
- 运行管理接口：提交执行、运行列表、运行详情、节点日志、取消运行

## 当前阶段（第三部分）已完成

- 采集节点三层执行管线：调用层 + 提取层 + CSV存储层
- 支持 URL 与 curl(bash) 两种调用配置输入
- 支持 API(JSON Path)、静态解析(XPath/CSS)、动态自动化(Playwright) 三种提取模式
- 支持详情页二次采集：从上游 CSV 字段读取 URL 列表继续抓取
- 支持基础反爬策略：手工代理池、请求重试、随机延迟、请求头伪装
- 新增采集调试接口：curl 解析、反爬全局配置读写

## 当前阶段（第四部分）已完成

- 入库节点模型层：定义表结构、字段类型、版本号，禁止直接 CSV 原样入库
- 字段映射层：支持 csv_field -> model_field 的映射、必填校验、默认值
- 迁移 SQL 预览：根据旧版/新版模型自动生成 ALTER 语句
- 入库执行：支持按批量将映射数据写入数据库（PostgreSQL/SQLite）
- 入库管理接口：模型校验、模型版本保存与查询、迁移预览/执行、入库预检

## 当前阶段（第五部分）已完成

- 分析节点真实执行：SQL 查询、结果导出、Python 单元执行
- SQL 只读安全校验：仅允许 SELECT/WITH，拦截 DDL/DML 和多语句
- 查询结果导出 Excel（openpyxl）
- 轻量 Python 执行环境：支持注入 result_rows/result_columns/result_df
- 分析管理接口：SQL 查询、按查询导出、Python 执行

## 当前阶段（第六部分）已完成

- React + Ant Design 前端工程初始化（Vite）
- 首页：DAG 可视化编排、工作流校验、执行与运行日志查看
- 采集页面：调用/存储/提取三层配置器 + 反爬策略面板
- 入库页面：模型设计、字段映射、迁移预览/执行、预检
- 分析页面：SQL 查询、Excel 导出、轻量 Python 编辑器

## 当前阶段（第七部分）已完成

- 新增系统标识与血缘图谱能力（后端可查询、前端可视化）
- 血缘图支持按 run_id / dataset_id / table_name 检索
- 图谱节点包含 run、task、dataset 三类，支持边关系展示
- 运行时引用增强：自动记录 storage_id、path、table_name
- 前端新增血缘图谱页面（/lineage）并接入查询交互

## 技术选型（已按你的确认锁定）

- 后端：Python 3.10+（推荐 3.12） + FastAPI + Pydantic v2
- DAG 校验：networkx
- 数据库：PostgreSQL（后续入库阶段接入）
- 执行模式：单机异步优先（保留分布式演进空间）
- 采集扩展方向：支持 API / 静态解析 / 动态自动化（后续阶段实现）
- 前端方向：React + Ant Design（后续阶段实现）

## 目录结构

```text
.
├─ backend/
│  ├─ src/dcap/
│  │  ├─ api/
│  │  ├─ core/
│  │  ├─ models/
│  │  ├─ runtime/
│  │  ├─ services/
│  │  └─ utils/
│  ├─ pyproject.toml
│  └─ README.md
├─ configs/
│  └─ workflows/example_workflow.yaml
├─ docs/architecture.md
├─ frontend/README.md
├─ infra/docker-compose.yml
└─ backend/tests/test_workflow_validation.py
```

## Windows 本机快速启动（后端）

1. 进入后端目录

```powershell
cd backend
```

2. 创建并激活虚拟环境

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

3. 安装依赖

```powershell
pip install -e .[dev]
```

4. 启动服务

```powershell
uvicorn dcap.main:app --reload
```

5. 打开接口文档

- http://127.0.0.1:8000/docs

## 第一阶段接口

- GET /api/v1/health
- POST /api/v1/workflow/validate
- POST /api/v1/workflow/dry-run

## 第二阶段接口

- POST /api/v1/workflow/execute
- GET /api/v1/workflow/runs
- GET /api/v1/workflow/runs/{run_id}
- GET /api/v1/workflow/runs/{run_id}/logs
- POST /api/v1/workflow/runs/{run_id}/cancel

## 第三阶段接口

- POST /api/v1/collection/parse-curl
- GET /api/v1/collection/anti-bot/config
- POST /api/v1/collection/anti-bot/config

## 第四阶段接口

- POST /api/v1/storage/model/validate
- POST /api/v1/storage/model/save
- GET /api/v1/storage/model/{model_id}/versions
- GET /api/v1/storage/model/{model_id}/versions/{version}
- POST /api/v1/storage/migration/preview
- POST /api/v1/storage/migration/apply
- POST /api/v1/storage/precheck

## 第五阶段接口

- POST /api/v1/analysis/sql/query
- POST /api/v1/analysis/sql/export
- POST /api/v1/analysis/sql/export-by-query
- POST /api/v1/analysis/python/execute

## 前端启动

```bash
cd frontend
npm install
npm run dev
```

前端开发端口默认 `5173`，通过 Vite 代理访问后端 `http://127.0.0.1:8000/api/v1`。

## 第七阶段接口

- GET /api/v1/lineage/runs
- GET /api/v1/lineage/runs/{run_id}/graph
- GET /api/v1/lineage/datasets/{dataset_id}/graph
- GET /api/v1/lineage/tables/{table_name}/graph

## 工作流示例

示例配置位于：

- configs/workflows/example_workflow.yaml

可先将该 YAML 内容作为请求体提交到 workflow/validate，再提交到 workflow/dry-run。

## 后续扩展原则

- 任何新节点能力必须先对齐统一契约层，再接入执行层
- 任何新节点输出都需要写入血缘协议，确保可追溯
- 所有前后端联动能力通过配置结构驱动，避免硬编码耦合

## 说明

- README 与文档默认使用中文
- 若后续实现与 PRD 出现歧义，将先与你确认再继续开发
