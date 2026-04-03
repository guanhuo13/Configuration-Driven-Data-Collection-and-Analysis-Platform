# data-collection-analysis-platform 第一阶段架构说明

## 1. 目标

第一阶段聚焦于“可扩展地基”：

- 建立配置驱动的统一任务契约
- 建立 DAG 拓扑校验与输入输出类型校验
- 建立分层 ID 和血缘事件协议
- 提供可启动的 FastAPI 基础壳与干跑执行入口

## 2. 分层结构

- backend: 后端服务与领域模型
- configs: 工作流配置样例
- docs: 架构设计与约束说明
- frontend: 前端预留目录
- infra: 本地依赖设施编排
- tests: 基础测试

## 3. 核心契约

任务节点包含以下基础属性：

- node_id: 节点标识
- node_type: collection/storage/analysis
- depends_on: 上游依赖列表
- input_bindings: 输入绑定（字面量或上游输出）
- output_bindings: 输出定义（输出键和数据制品类型）
- parameters: 节点执行参数

工作流包含：

- workflow_id
- name
- nodes
- global_parameters

## 4. 校验策略

- 节点 ID 唯一性
- 依赖节点存在性
- DAG 无环校验
- 输入引用存在性校验
- 输入输出制品类型一致性校验

## 5. 执行模型

当前执行器为单机异步干跑模型：

- 按拓扑序执行节点
- 输出节点状态流转（waiting/running/success/failed）
- 将关键运行事件写入 runs/<run_id>/lineage.jsonl

后续可在不破坏契约层的前提下替换为分布式调度器。

## 6. ID 与血缘

ID 前缀设计：

- col: 采集节点相关
- sto: 入库节点相关
- ana: 分析节点相关
- flow: 工作流
- store: 存储目标
- run: 运行实例
- evt: 血缘事件
- ds: 数据集

血缘事件记录每个节点在某次运行中的输入、输出、状态与时间戳，支持后续图谱展示。

## 7. 第二阶段执行核心

执行层由以下模块构成：

- WorkflowExecutionEngine: DAG 调度与并发控制
- InMemoryRunStore: 运行状态、节点状态、日志管理
- RuntimeArtifactStore: 上游输出与下游输入绑定解析
- NodeHandlerRegistry: 节点执行适配层（当前为占位处理器）

执行特性：

- 工作流级并发配置 max_concurrency
- 工作流失败策略 failure_policy
- 节点级重试、超时、继续执行策略
- 支持运行取消与节点日志查询

当前运行存储为内存实现，后续可替换为数据库存储而不改变调度器接口。

## 8. 第三阶段采集核心

采集模块按三层解耦：

- 调用层：URL/curl 请求标准化，统一 HTTP 请求执行器
- 提取层：API(JSON Path)、静态(XPath/CSS)、动态(浏览器自动化)
- 存储层：提取结果 CSV 落地，原始响应可选 JSONL 落地

关键能力：

- 详情页二次采集支持：从上游 CSV 字段读取 URL 列表
- 反爬策略支持：手工代理池、请求重试、随机延迟、请求头伪装
- 全局反爬配置可通过 API 动态更新，采集节点执行时实时读取

动态自动化当前通过 Playwright 接口接入，若环境未安装 Playwright 会返回明确错误信息。

## 9. 第四阶段入库核心

入库模块按“模型层优先”设计：

- TableModel 定义表结构、字段类型、版本
- FieldMapping 定义 CSV 字段到模型字段映射
- MigrationPreview 根据模型差异生成 ALTER SQL
- StoragePipeline 负责预检、建表、批量入库、结果输出

核心约束：

- 不允许跳过模型层直接写入数据库
- 模型版本通过文件注册表持久化在 configs/schema
- 迁移 SQL 先预览再执行，保证可审阅

## 10. 第五阶段分析核心

分析模块由以下能力组成：

- SQL 只读查询执行（SELECT/WITH）
- SQL 安全校验（拦截写操作与多语句）
- 查询结果导出 Excel
- 轻量 Python 单元执行，支持 result_rows/result_columns/result_df 注入

analysis 节点会在执行引擎中读取上游 table 输入并执行模板 SQL（支持 {table_name} 占位替换）。

## 11. 第七阶段系统标识与血缘图谱

第七阶段新增血缘查询层，用于把运行期 lineage 事件转换为可视化图结构：

- 查询范围：run_id / dataset_id / table_name
- 图谱节点：run、task、dataset
- 图谱边：contains、depends_on、produced、consumed_by

运行期输出引用会自动补充：

- storage_id
- path（csv_path/raw_path/file_path）
- table_name

前端通过 /lineage 页面读取图谱 API 并渲染交互式追踪视图。
