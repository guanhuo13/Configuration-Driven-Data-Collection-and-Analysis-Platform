import { PlayCircleOutlined, SyncOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Col,
  Descriptions,
  Empty,
  Input,
  message,
  Row,
  Space,
  Table,
  Typography,
} from "antd";
import { useEffect, useMemo, useState } from "react";
import ReactFlow, { Background, Controls, MarkerType } from "reactflow";
import "reactflow/dist/style.css";

import StatusTag from "../components/StatusTag";
import { workflowApi } from "../api/client";

const defaultWorkflow = {
  workflow_id: "wf_news_demo",
  name: "新闻采集到分析示例",
  execution: {
    max_concurrency: 3,
    failure_policy: "fail_fast",
  },
  nodes: [
    {
      node_id: "col_news_api",
      node_type: "collection",
      name: "新闻采集",
      depends_on: [],
      input_bindings: [],
      output_bindings: [{ output_key: "table_input", artifact_type: "table" }],
      parameters: {
        call: { input_mode: "url", url: "https://example.com/api/news", method: "GET" },
        storage: { storage_name: "news_csv", storage_path: "runs/collection" },
        extract: { mode: "api", parser: "json_path", item_selector: "items", rules: [] },
      },
    },
    {
      node_id: "sto_news",
      node_type: "storage",
      name: "入库模型",
      depends_on: ["col_news_api"],
      input_bindings: [
        {
          input_key: "source_csv",
          artifact_type: "csv",
          source_node_id: "col_news_api",
          source_output_key: "table_input",
        },
      ],
      output_bindings: [{ output_key: "table_output", artifact_type: "table" }],
      parameters: { table_name: "news_article", model_version: "v1", source_input_key: "source_csv" },
    },
    {
      node_id: "ana_news",
      node_type: "analysis",
      name: "SQL分析",
      depends_on: ["sto_news"],
      input_bindings: [
        {
          input_key: "table_input",
          artifact_type: "table",
          source_node_id: "sto_news",
          source_output_key: "table_output",
        },
      ],
      output_bindings: [{ output_key: "query_result", artifact_type: "query_result" }],
      parameters: {
        sql: {
          database_url: "sqlite:///./runs/demo.db",
          query: "SELECT * FROM {table_name}",
          source_input_key: "table_input",
          max_rows: 50,
        },
      },
    },
  ],
};

const runColumns = [
  { title: "Run ID", dataIndex: "run_id", key: "run_id" },
  { title: "Workflow", dataIndex: "workflow_name", key: "workflow_name" },
  {
    title: "状态",
    dataIndex: "status",
    key: "status",
    render: (value) => <StatusTag value={value} />,
  },
  { title: "创建时间", dataIndex: "created_at", key: "created_at" },
];

function statusToColor(status) {
  if (status === "success") return "#c6f6ec";
  if (status === "failed") return "#ffe1df";
  if (status === "running") return "#fff0c7";
  if (status === "cancelled") return "#e8edf2";
  return "#ffffff";
}

export default function HomePage() {
  const [workflowText, setWorkflowText] = useState(JSON.stringify(defaultWorkflow, null, 2));
  const [validateResult, setValidateResult] = useState(null);
  const [dryRunResult, setDryRunResult] = useState(null);
  const [runs, setRuns] = useState([]);
  const [selectedRunId, setSelectedRunId] = useState("");
  const [selectedRun, setSelectedRun] = useState(null);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    refreshRuns();
  }, []);

  const workflowObject = useMemo(() => {
    try {
      return JSON.parse(workflowText);
    } catch {
      return null;
    }
  }, [workflowText]);

  const graph = useMemo(() => {
    if (!workflowObject?.nodes) return { nodes: [], edges: [] };
    const nodeRecords = selectedRun?.node_records || {};

    const nodes = workflowObject.nodes.map((node, index) => {
      const col = index % 3;
      const row = Math.floor(index / 3);
      const nodeStatus = nodeRecords[node.node_id]?.status;
      return {
        id: node.node_id,
        data: {
          label: `${node.name}\n${node.node_id}`,
        },
        position: { x: 70 + col * 300, y: 50 + row * 180 },
        style: {
          width: 220,
          padding: 8,
          borderRadius: 12,
          border: "1px solid #9ab9bc",
          background: statusToColor(nodeStatus),
          whiteSpace: "pre-line",
          fontWeight: 600,
          fontSize: 13,
        },
      };
    });

    const edges = [];
    workflowObject.nodes.forEach((node) => {
      node.depends_on.forEach((depNodeId) => {
        edges.push({
          id: `${depNodeId}-${node.node_id}`,
          source: depNodeId,
          target: node.node_id,
          animated: true,
          markerEnd: { type: MarkerType.ArrowClosed, color: "#0a7f7a" },
          style: { stroke: "#0a7f7a" },
        });
      });
    });
    return { nodes, edges };
  }, [workflowObject, selectedRun]);

  const parseWorkflow = () => {
    try {
      const parsed = JSON.parse(workflowText);
      return parsed;
    } catch {
      message.error("工作流 JSON 不是合法格式");
      return null;
    }
  };

  const refreshRuns = async () => {
    try {
      const data = await workflowApi.listRuns();
      setRuns(data);
    } catch (error) {
      message.error(`拉取运行列表失败: ${error.message}`);
    }
  };

  const inspectRun = async (runId) => {
    try {
      setLoading(true);
      const [runDetail, runLogs] = await Promise.all([workflowApi.getRun(runId), workflowApi.getLogs(runId)]);
      setSelectedRunId(runId);
      setSelectedRun(runDetail);
      setLogs(runLogs);
    } catch (error) {
      message.error(`查询运行详情失败: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const onValidate = async () => {
    const payload = parseWorkflow();
    if (!payload) return;
    try {
      setLoading(true);
      const data = await workflowApi.validate(payload);
      setValidateResult(data);
      message.success(data.valid ? "配置校验通过" : "配置存在问题，请查看错误列表");
    } catch (error) {
      message.error(`校验失败: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const onDryRun = async () => {
    const payload = parseWorkflow();
    if (!payload) return;
    try {
      setLoading(true);
      const data = await workflowApi.dryRun(payload);
      setDryRunResult(data);
      message.success("Dry-run 完成");
    } catch (error) {
      message.error(`Dry-run 失败: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const onExecute = async () => {
    const payload = parseWorkflow();
    if (!payload) return;
    try {
      setLoading(true);
      const data = await workflowApi.execute(payload);
      if (data.accepted && data.run_id) {
        message.success(`已提交执行: ${data.run_id}`);
        await refreshRuns();
      } else {
        message.warning(data.message || "执行请求未被接受");
      }
    } catch (error) {
      message.error(`执行失败: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const onCancel = async () => {
    if (!selectedRunId) return;
    try {
      setLoading(true);
      await workflowApi.cancel(selectedRunId);
      message.success("已发送取消请求");
      await inspectRun(selectedRunId);
      await refreshRuns();
    } catch (error) {
      message.error(`取消失败: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <Space direction="vertical" size={16} style={{ width: "100%" }} className="fade-stagger">
      <div className="hero-panel">
        <Typography.Title level={3} style={{ color: "#ebfffd", marginTop: 0 }}>
          DAG 工作流编排与运行状态中心
        </Typography.Title>
        <Typography.Paragraph style={{ color: "#cdeae6", marginBottom: 0 }}>
          可视化连接采集、入库、分析节点，实时校验配置并追踪执行日志。
        </Typography.Paragraph>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={11}>
          <Card className="surface-card" title="工作流配置 JSON" extra={<Button onClick={onValidate}>实时校验</Button>}>
            <Input.TextArea
              value={workflowText}
              onChange={(event) => setWorkflowText(event.target.value)}
              autoSize={{ minRows: 18, maxRows: 26 }}
              className="code-box"
            />
            <Space wrap style={{ marginTop: 14 }}>
              <Button type="primary" icon={<PlayCircleOutlined />} loading={loading} onClick={onExecute}>
                提交执行
              </Button>
              <Button onClick={onDryRun} loading={loading}>
                Dry-run
              </Button>
              <Button icon={<SyncOutlined />} onClick={refreshRuns}>
                刷新运行列表
              </Button>
            </Space>
          </Card>
        </Col>

        <Col xs={24} lg={13}>
          <Card className="surface-card" title="可视化 DAG" style={{ height: "100%" }}>
            <div style={{ height: 430, borderRadius: 12, border: "1px solid #d8e5e4", overflow: "hidden" }}>
              <ReactFlow nodes={graph.nodes} edges={graph.edges} fitView panOnScroll>
                <Background color="#d9e3e2" gap={16} />
                <Controls />
              </ReactFlow>
            </div>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={14}>
          <Card className="surface-card" title="运行历史">
            <Table
              rowKey="run_id"
              columns={[
                ...runColumns,
                {
                  title: "操作",
                  key: "action",
                  render: (_, record) => (
                    <Space>
                      <Button size="small" onClick={() => inspectRun(record.run_id)}>
                        查看
                      </Button>
                    </Space>
                  ),
                },
              ]}
              dataSource={runs}
              size="small"
              pagination={{ pageSize: 5 }}
            />
          </Card>
        </Col>

        <Col xs={24} lg={10}>
          <Card
            className="surface-card"
            title={selectedRun ? `运行详情: ${selectedRun.run_id}` : "运行详情"}
            extra={
              selectedRun ? (
                <Button danger size="small" onClick={onCancel}>
                  取消运行
                </Button>
              ) : null
            }
          >
            {selectedRun ? (
              <Space direction="vertical" style={{ width: "100%" }}>
                <Descriptions column={1} size="small" bordered>
                  <Descriptions.Item label="工作流">{selectedRun.workflow_name}</Descriptions.Item>
                  <Descriptions.Item label="状态">
                    <StatusTag value={selectedRun.status} />
                  </Descriptions.Item>
                  <Descriptions.Item label="失败策略">{selectedRun.failure_policy}</Descriptions.Item>
                </Descriptions>
                <Typography.Text type="secondary">最近日志</Typography.Text>
                {logs.length === 0 ? (
                  <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无日志" />
                ) : (
                  <div style={{ maxHeight: 180, overflowY: "auto", border: "1px solid #dce6e5", borderRadius: 8, padding: 8 }}>
                    {logs.slice(-8).map((entry) => (
                      <div key={`${entry.node_id}-${entry.occurred_at}-${entry.message}`} style={{ marginBottom: 8 }}>
                        <Space size={8}>
                          <Typography.Text strong>{entry.node_id}</Typography.Text>
                          <StatusTag value={entry.status} />
                        </Space>
                        <div style={{ fontSize: 12, color: "#516973" }}>{entry.message}</div>
                      </div>
                    ))}
                  </div>
                )}
              </Space>
            ) : (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="请选择运行记录查看" />
            )}
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <Card className="surface-card" title="配置校验结果">
            {!validateResult ? (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="尚未校验" />
            ) : (
              <Descriptions column={1} bordered size="small">
                <Descriptions.Item label="是否有效">{String(validateResult.valid)}</Descriptions.Item>
                <Descriptions.Item label="拓扑顺序">
                  {validateResult.topological_order?.join(" -> ") || "-"}
                </Descriptions.Item>
                <Descriptions.Item label="错误">{(validateResult.errors || []).join("; ") || "无"}</Descriptions.Item>
                <Descriptions.Item label="警告">{(validateResult.warnings || []).join("; ") || "无"}</Descriptions.Item>
              </Descriptions>
            )}
          </Card>
        </Col>

        <Col xs={24} lg={12}>
          <Card className="surface-card" title="Dry-run 输出">
            {!dryRunResult ? (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="尚未执行 Dry-run" />
            ) : (
              <Input.TextArea
                value={JSON.stringify(dryRunResult, null, 2)}
                autoSize={{ minRows: 10, maxRows: 16 }}
                readOnly
                className="code-box"
              />
            )}
          </Card>
        </Col>
      </Row>
    </Space>
  );
}
