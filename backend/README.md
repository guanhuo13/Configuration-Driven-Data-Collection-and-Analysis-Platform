# Backend 开发说明

## 启动

1. 在 backend 目录创建虚拟环境并安装依赖
2. 启动命令：

```bash
uvicorn dcap.main:app --reload
```

默认地址：

- http://127.0.0.1:8000/api/v1/health
- http://127.0.0.1:8000/docs

## 核心接口

- POST /api/v1/workflow/validate: 校验工作流配置
- POST /api/v1/workflow/dry-run: 同步执行并返回结果
- POST /api/v1/workflow/execute: 提交后台异步执行
- GET /api/v1/workflow/runs: 列出运行记录
- GET /api/v1/workflow/runs/{run_id}: 查询运行详情
- GET /api/v1/workflow/runs/{run_id}/logs: 查询节点日志
- POST /api/v1/workflow/runs/{run_id}/cancel: 请求取消运行

## 执行层说明

- 默认单机异步执行，按 DAG 依赖和并发上限调度
- 节点支持 max_retries/retry_backoff_seconds/timeout_seconds/continue_on_error
- 工作流支持 failure_policy（fail_fast 或 continue_on_error）

## 采集层说明（第三阶段）

- 采集节点支持调用-提取-存储三层解耦
- 调用层支持 URL 与 curl(bash) 输入
- 提取层支持 API / 静态解析 / 动态自动化
- 存储层默认写入本地 CSV，并可落地 raw jsonl 响应
- 支持详情页二次采集：读取上游 CSV 字段作为 URL 列表

新增接口：

- POST /api/v1/collection/parse-curl
- GET /api/v1/collection/anti-bot/config
- POST /api/v1/collection/anti-bot/config

## 入库层说明（第四阶段）

- 入库节点通过模型层驱动，不直接把 CSV 原样写库
- 支持字段映射规则与必填校验
- 支持迁移 SQL 预览（模型版本差异 -> ALTER 语句）
- 支持迁移执行与入库预检

新增接口：

- POST /api/v1/storage/model/validate
- POST /api/v1/storage/model/save
- GET /api/v1/storage/model/{model_id}/versions
- GET /api/v1/storage/model/{model_id}/versions/{version}
- POST /api/v1/storage/migration/preview
- POST /api/v1/storage/migration/apply
- POST /api/v1/storage/precheck

## 分析层说明（第五阶段）

- analysis 节点接入任务流执行器
- 支持只读 SQL 查询与分页
- 支持查询结果导出 Excel
- 支持轻量 Python cell 执行（notebook-like 后端）

新增接口：

- POST /api/v1/analysis/sql/query
- POST /api/v1/analysis/sql/export
- POST /api/v1/analysis/sql/export-by-query
- POST /api/v1/analysis/python/execute

## 血缘图谱说明（第七阶段）

- 运行时写入 lineage.jsonl 已接入查询服务
- 支持按 run / dataset / table 三种方式查询血缘图
- 输出图结构包含 nodes + edges，可直接前端渲染
- 数据引用补充 storage_id/path/table_name 元信息

新增接口：

- GET /api/v1/lineage/runs
- GET /api/v1/lineage/runs/{run_id}/graph
- GET /api/v1/lineage/datasets/{dataset_id}/graph
- GET /api/v1/lineage/tables/{table_name}/graph
