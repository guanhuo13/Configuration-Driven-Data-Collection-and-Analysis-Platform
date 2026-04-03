# 前端（第六部分）

本目录是 data-collection-analysis-platform 的前端实现，技术栈为 React + Ant Design + Vite。

## 功能概览

- 首页工作流：
	- DAG 可视化编排（采集/入库/分析节点）
	- 工作流 JSON 实时校验
	- dry-run、execute、运行记录与日志查看
- 采集节点页面：
	- 调用/存储/提取分层配置
	- curl 解析
	- 提取规则预览
	- 反爬配置读取与保存
- 入库节点页面：
	- 模型字段可视化设计
	- 模型校验/保存
	- 版本查询、迁移 SQL 预览与执行
	- CSV 入库预检
- 分析面板：
	- SQL 查询
	- 查询结果 Excel 导出
	- 轻量 Python 单元执行
	- 查询结果一键导入 Python 模板
- 系统标识与血缘图谱：
	- 按 run_id / dataset_id / table_name 查询
	- 图谱可视化节点关系（run/task/dataset）
	- 点击节点查看元信息详情

## 启动方式

1. 启动后端（默认 8000）
2. 前端目录安装依赖并启动

```bash
cd frontend
npm install
npm run dev
```

开发环境下，前端使用 Vite 代理访问后端 `/api/v1`。

## 关键文件

- src/pages/HomePage.jsx
- src/pages/CollectionPage.jsx
- src/pages/StoragePage.jsx
- src/pages/AnalysisPage.jsx
- src/pages/LineagePage.jsx
- src/api/client.js
