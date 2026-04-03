import { SearchOutlined } from "@ant-design/icons";
import {
  Button,
  Card,
  Col,
  Empty,
  Input,
  message,
  Row,
  Segmented,
  Space,
  Table,
  Tag,
  Typography,
} from "antd";
import { useEffect, useMemo, useState } from "react";
import ReactFlow, { Background, Controls, MarkerType } from "reactflow";
import "reactflow/dist/style.css";

import { lineageApi } from "../api/client";

function shortenText(value, maxLen = 28) {
  if (!value) return "";
  const text = String(value);
  if (text.length <= maxLen) return text;
  return `${text.slice(0, maxLen)}...`;
}

function buildGraphElements(graph) {
  const groups = {
    run: [],
    task: [],
    dataset: [],
  };

  for (const node of graph?.nodes || []) {
    const kind = node.node_kind || "dataset";
    if (!groups[kind]) {
      groups.dataset.push(node);
      continue;
    }
    groups[kind].push(node);
  }

  const allKinds = ["run", "task", "dataset"];
  const nodes = [];
  for (let col = 0; col < allKinds.length; col += 1) {
    const kind = allKinds[col];
    const rows = groups[kind] || [];
    rows.forEach((item, idx) => {
      nodes.push({
        id: item.node_id,
        data: {
          label: `${shortenText(item.label, 32)}\n${item.node_kind}`,
          meta: item.metadata || {},
        },
        position: {
          x: 80 + col * 360,
          y: 60 + idx * 130,
        },
        style: {
          width: 250,
          whiteSpace: "pre-line",
          wordBreak: "break-all",
          borderRadius: 12,
          border: "1px solid #98b7bb",
          padding: 10,
          fontWeight: 600,
          background:
            item.node_kind === "run"
              ? "#e4f9f6"
              : item.node_kind === "task"
                ? "#fff8e5"
                : "#f2f5ff",
        },
      });
    });
  }

  const edges = (graph?.edges || []).map((edge) => ({
    id: edge.edge_id,
    source: edge.source,
    target: edge.target,
    label: edge.relation,
    markerEnd: { type: MarkerType.ArrowClosed, color: "#3a7a84" },
    style: { stroke: "#3a7a84" },
    labelStyle: { fill: "#335a63", fontWeight: 600 },
  }));

  return { nodes, edges };
}

export default function LineagePage() {
  const [mode, setMode] = useState("run");
  const [runs, setRuns] = useState([]);
  const [runIdInput, setRunIdInput] = useState("");
  const [datasetIdInput, setDatasetIdInput] = useState("");
  const [tableNameInput, setTableNameInput] = useState("");
  const [graph, setGraph] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    refreshRuns();
  }, []);

  const refreshRuns = async () => {
    try {
      const data = await lineageApi.listRuns();
      setRuns(data || []);
    } catch (error) {
      message.error(`读取运行列表失败: ${error.message}`);
    }
  };

  const loadRunGraph = async (runId) => {
    try {
      setLoading(true);
      const data = await lineageApi.runGraph(runId);
      setGraph(data);
      setSelectedNode(null);
      message.success(`已加载 run 图谱: ${runId}`);
    } catch (error) {
      message.error(`读取 run 图谱失败: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const loadDatasetGraph = async () => {
    if (!datasetIdInput.trim()) {
      message.warning("请先输入 dataset_id");
      return;
    }
    try {
      setLoading(true);
      const data = await lineageApi.datasetGraph(datasetIdInput.trim());
      setGraph(data);
      setSelectedNode(null);
      message.success("已加载 dataset 图谱");
    } catch (error) {
      message.error(`读取 dataset 图谱失败: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const loadTableGraph = async () => {
    if (!tableNameInput.trim()) {
      message.warning("请先输入 table_name");
      return;
    }
    try {
      setLoading(true);
      const data = await lineageApi.tableGraph(tableNameInput.trim());
      setGraph(data);
      setSelectedNode(null);
      message.success("已加载 table 图谱");
    } catch (error) {
      message.error(`读取 table 图谱失败: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  const flowData = useMemo(() => buildGraphElements(graph), [graph]);

  return (
    <Space direction="vertical" size={16} style={{ width: "100%" }} className="fade-stagger">
      <div className="hero-panel">
        <Typography.Title level={3} style={{ color: "#ebfffd", marginTop: 0 }}>
          系统标识与血缘图谱
        </Typography.Title>
        <Typography.Paragraph style={{ color: "#cdeae6", marginBottom: 0 }}>
          按 run、dataset、table 追踪全链路数据流向，定位来源、处理节点与最终落库位置。
        </Typography.Paragraph>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={8}>
          <Card className="surface-card" title="查询入口" extra={<Button onClick={refreshRuns}>刷新 runs</Button>}>
            <Segmented
              value={mode}
              onChange={setMode}
              options={[
                { label: "按 Run", value: "run" },
                { label: "按 Dataset", value: "dataset" },
                { label: "按 Table", value: "table" },
              ]}
              style={{ marginBottom: 12 }}
            />

            {mode === "run" ? (
              <Space direction="vertical" style={{ width: "100%" }}>
                <Input
                  placeholder="输入 run_id"
                  value={runIdInput}
                  onChange={(event) => setRunIdInput(event.target.value)}
                  suffix={<SearchOutlined />}
                />
                <Button type="primary" onClick={() => loadRunGraph(runIdInput.trim())} loading={loading}>
                  查询 run 图谱
                </Button>

                <Table
                  size="small"
                  rowKey="run_id"
                  dataSource={runs}
                  tableLayout="fixed"
                  scroll={{ x: 420 }}
                  pagination={{ pageSize: 5 }}
                  columns={[
                    {
                      title: "run_id",
                      dataIndex: "run_id",
                      key: "run_id",
                      width: 150,
                      ellipsis: true,
                      render: (value) => (
                        <Typography.Text ellipsis={{ tooltip: value }} style={{ maxWidth: 140, display: "block" }}>
                          {value}
                        </Typography.Text>
                      ),
                    },
                    {
                      title: "workflow",
                      dataIndex: "workflow_id",
                      key: "workflow_id",
                      width: 120,
                      ellipsis: true,
                      render: (value) => (
                        <Typography.Text ellipsis={{ tooltip: value }} style={{ maxWidth: 110, display: "block" }}>
                          {value}
                        </Typography.Text>
                      ),
                    },
                    { title: "events", dataIndex: "event_count", key: "event_count", width: 70 },
                    {
                      title: "操作",
                      key: "op",
                      width: 70,
                      render: (_, row) => (
                        <Button size="small" onClick={() => loadRunGraph(row.run_id)}>
                          查看
                        </Button>
                      ),
                    },
                  ]}
                />
              </Space>
            ) : null}

            {mode === "dataset" ? (
              <Space direction="vertical" style={{ width: "100%" }}>
                <Input
                  placeholder="输入 dataset_id，如 ds_20260328101010_a1b2c3"
                  value={datasetIdInput}
                  onChange={(event) => setDatasetIdInput(event.target.value)}
                />
                <Button type="primary" onClick={loadDatasetGraph} loading={loading}>
                  查询 dataset 图谱
                </Button>
              </Space>
            ) : null}

            {mode === "table" ? (
              <Space direction="vertical" style={{ width: "100%" }}>
                <Input
                  placeholder="输入 table_name，如 news_article"
                  value={tableNameInput}
                  onChange={(event) => setTableNameInput(event.target.value)}
                />
                <Button type="primary" onClick={loadTableGraph} loading={loading}>
                  查询 table 图谱
                </Button>
              </Space>
            ) : null}
          </Card>
        </Col>

        <Col xs={24} lg={16}>
          <Card
            className="surface-card"
            title="图谱画布"
            extra={
              graph ? (
                <Space>
                  <Tag color="blue">scope: {graph.scope}</Tag>
                  <Tag color="processing">events: {graph.event_count}</Tag>
                </Space>
              ) : null
            }
          >
            {graph ? (
              <div style={{ height: 560, border: "1px solid #d4e4e3", borderRadius: 10, overflow: "hidden" }}>
                <ReactFlow
                  nodes={flowData.nodes}
                  edges={flowData.edges}
                  fitView
                  onNodeClick={(_, node) => setSelectedNode(node)}
                >
                  <Background color="#d5e4e2" gap={16} />
                  <Controls />
                </ReactFlow>
              </div>
            ) : (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="选择查询条件后展示血缘图谱" />
            )}
          </Card>
        </Col>
      </Row>

      <Card className="surface-card" title="节点详情">
        {!selectedNode ? (
          <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="点击图中的节点查看详情" />
        ) : (
          <Space direction="vertical" style={{ width: "100%" }}>
            <Typography.Text strong>{selectedNode.id}</Typography.Text>
            <Input.TextArea
              className="code-box"
              readOnly
              autoSize={{ minRows: 8, maxRows: 18 }}
              value={JSON.stringify(selectedNode.data?.meta || {}, null, 2)}
            />
          </Space>
        )}
      </Card>
    </Space>
  );
}
