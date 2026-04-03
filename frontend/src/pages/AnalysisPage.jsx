import {
  Button,
  Card,
  Col,
  Empty,
  Form,
  Input,
  InputNumber,
  message,
  Row,
  Space,
  Table,
  Tag,
  Typography,
} from "antd";
import { useEffect, useMemo, useState } from "react";

import { analysisApi, getPreferredApiBase, storageApi } from "../api/client";

const defaultPythonCode = `print("开始分析")
print("结果行数:", len(result_rows))
if result_rows:
    top = result_rows[0]
    _result = {"first_row": top, "row_count": len(result_rows)}
else:
    _result = {"first_row": None, "row_count": 0}
`;

const analysisDraftStorageKey = "dcap.analysis.draft";

const resultPageSizeOptions = ["10", "50", "100"];

function resolveFilesApiBase() {
  const preferred = String(getPreferredApiBase() || "").trim();
  if (!preferred) {
    return "/api";
  }
  return preferred.replace(/\/api\/v1\/?$/i, "/api");
}

function fallbackCopyText(text) {
  if (typeof document === "undefined") {
    throw new Error("当前环境不支持复制");
  }

  const input = document.createElement("textarea");
  input.value = text;
  input.setAttribute("readonly", "readonly");
  input.style.position = "absolute";
  input.style.left = "-9999px";
  document.body.appendChild(input);
  input.select();

  const success = document.execCommand("copy");
  document.body.removeChild(input);
  if (!success) {
    throw new Error("浏览器复制失败");
  }
}

async function copyText(text) {
  if (!text) {
    return;
  }

  if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
    await navigator.clipboard.writeText(text);
    return;
  }

  fallbackCopyText(text);
}

const readAnalysisDraft = () => {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    const raw = window.sessionStorage.getItem(analysisDraftStorageKey);
    if (!raw) {
      return null;
    }
    const parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") {
      return null;
    }
    return {
      databaseUrl: typeof parsed.databaseUrl === "string" ? parsed.databaseUrl : "",
      query: typeof parsed.query === "string" ? parsed.query : "",
      pythonCode: typeof parsed.pythonCode === "string" ? parsed.pythonCode : "",
    };
  } catch {
    return null;
  }
};

export default function AnalysisPage() {
  const savedDraft = readAnalysisDraft();
  const [databaseUrl, setDatabaseUrl] = useState(savedDraft?.databaseUrl || "sqlite:///./runs/demo.db");
  const [query, setQuery] = useState(savedDraft?.query || "SELECT 1 AS demo_value");
  const [maxRows, setMaxRows] = useState(1000);
  const [offset, setOffset] = useState(0);

  const [queryResult, setQueryResult] = useState(null);
  const [exportInfo, setExportInfo] = useState(null);
  const [resultPageSize, setResultPageSize] = useState(10);
  const [resultPageCurrent, setResultPageCurrent] = useState(1);

  const [pythonCode, setPythonCode] = useState(savedDraft?.pythonCode || defaultPythonCode);
  const [pythonStdout, setPythonStdout] = useState("");
  const [pythonResult, setPythonResult] = useState(null);
  const [pythonError, setPythonError] = useState("");

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }
    try {
      window.sessionStorage.setItem(
        analysisDraftStorageKey,
        JSON.stringify({
          databaseUrl,
          query,
          pythonCode,
        })
      );
    } catch {
      // Ignore quota and serialization errors.
    }
  }, [databaseUrl, query, pythonCode]);

  useEffect(() => {
    setResultPageCurrent(1);
  }, [queryResult?.row_count]);

  const onCopyByRightClick = async (text, hint) => {
    if (!text) {
      message.warning("当前内容为空，无法复制");
      return;
    }

    try {
      await copyText(text);
      message.success(`${hint}已复制`);
    } catch (error) {
      message.error(`复制失败: ${error.message}`);
    }
  };

  const onSelectDatabaseFile = async () => {
    try {
      const data = await storageApi.selectDatabaseFile();
      const selected = String(data?.file_path || "").trim();
      if (!selected) {
        message.warning("未返回数据库文件路径");
        return;
      }
      const normalizedPath = selected.replace(/\\/g, "/");
      setDatabaseUrl(`sqlite:///${normalizedPath}`);
      message.success(`已选择数据库: ${selected}`);
    } catch (error) {
      message.error(`选择数据库文件失败: ${error.message}`);
    }
  };

  const runQuery = async () => {
    try {
      const data = await analysisApi.query({
        database_url: databaseUrl,
        query,
        max_rows: maxRows,
        offset,
      });
      setQueryResult(data);
      setExportInfo(null);
      message.success(`查询完成，返回 ${data.row_count} 行`);
    } catch (error) {
      message.error(`SQL 查询失败: ${error.message}`);
    }
  };

  const runExport = async () => {
    try {
      const data = await analysisApi.exportByQuery({
        database_url: databaseUrl,
        query,
        max_rows: maxRows,
        offset,
        output_dir: "runs/analysis",
      });
      setQueryResult(data.query_result);
      setExportInfo(data.export);
      const downloadUrl = `${resolveFilesApiBase()}/files/download?path=${encodeURIComponent(data.export.file_path)}`;
      const anchor = document.createElement("a");
      anchor.href = downloadUrl;
      anchor.target = "_blank";
      anchor.rel = "noopener noreferrer";
      document.body.appendChild(anchor);
      anchor.click();
      document.body.removeChild(anchor);
      message.success("已触发浏览器下载，请查看默认下载目录");
    } catch (error) {
      message.error(`导出失败: ${error.message}`);
    }
  };

  const runPython = async () => {
    try {
      const data = await analysisApi.executePython({
        code: pythonCode,
        variables: {
          database_url: databaseUrl,
        },
        result_rows: queryResult?.rows || [],
        result_columns: queryResult?.columns || [],
        allowed_modules: ["math", "statistics", "json", "datetime"],
      });

      setPythonStdout(data.stdout || "");
      setPythonResult(data.result_preview);
      setPythonError(data.error || "");
      if (data.success) {
        message.success("Python 单元执行成功");
      } else {
        message.warning("Python 单元执行失败，请查看错误");
      }
    } catch (error) {
      message.error(`Python 执行失败: ${error.message}`);
    }
  };

  const importResultTemplate = () => {
    setPythonCode(`print("列信息:", result_columns)
print("样本前3行:", result_rows[:3])
_result = {
    "columns": result_columns,
    "rows": len(result_rows),
}
`);
  };

  const resultColumns = useMemo(() => {
    if (!queryResult?.columns?.length) return [];
    return queryResult.columns.map((key) => ({
      title: key,
      dataIndex: key,
      key,
      ellipsis: true,
      onHeaderCell: () => ({
        onContextMenu: () => {
          void onCopyByRightClick(String(key || ""), "表头");
        },
      }),
      onCell: (record) => ({
        onContextMenu: () => {
          const value = record?.[key];
          void onCopyByRightClick(value == null ? "" : String(value), "单元格");
        },
      }),
    }));
  }, [queryResult]);

  return (
    <Space direction="vertical" size={16} style={{ width: "100%" }} className="fade-stagger">
      <div className="hero-panel">
        <Typography.Title level={3} style={{ color: "#ebfffd", marginTop: 0 }}>
          分析面板：SQL + Python 交互式探索
        </Typography.Title>
        <Typography.Paragraph style={{ color: "#cdeae6", marginBottom: 0 }}>
          SQL 只读查询、Excel 导出、结果一键注入 Python 单元，形成轻量 notebook 工作流。
        </Typography.Paragraph>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={12}>
          <Card className="surface-card" title="SQL 查询区">
            <Form layout="vertical">
              <Form.Item label="database_url">
                <Space.Compact style={{ width: "100%" }}>
                  <Input value={databaseUrl} onChange={(event) => setDatabaseUrl(event.target.value)} />
                  <Button onClick={onSelectDatabaseFile}>选择系统目录数据库</Button>
                </Space.Compact>
              </Form.Item>
              <Row gutter={10}>
                <Col span={12}>
                  <Form.Item label="max_rows">
                    <InputNumber min={1} max={50000} value={maxRows} onChange={(value) => setMaxRows(value || 1000)} style={{ width: "100%" }} />
                  </Form.Item>
                </Col>
                <Col span={12}>
                  <Form.Item label="offset">
                    <InputNumber min={0} value={offset} onChange={(value) => setOffset(value || 0)} style={{ width: "100%" }} />
                  </Form.Item>
                </Col>
              </Row>
              <Form.Item label="SQL">
                <Input.TextArea className="code-box" autoSize={{ minRows: 8 }} value={query} onChange={(event) => setQuery(event.target.value)} />
              </Form.Item>

              <Space wrap>
                <Button type="primary" onClick={runQuery}>
                  运行 SQL
                </Button>
                <Button onClick={runExport}>导出查询结果集</Button>
                <Button onClick={importResultTemplate}>一键导入 Python 模板</Button>
              </Space>

              {exportInfo ? (
                <div style={{ marginTop: 12 }}>
                  <Tag color="success">导出完成</Tag>
                  <Typography.Text>{exportInfo.file_path}</Typography.Text>
                </div>
              ) : null}
            </Form>
          </Card>
        </Col>

        <Col xs={24} lg={12}>
          <Card className="surface-card" title="Python 编辑器">
            <Input.TextArea className="code-box" autoSize={{ minRows: 14 }} value={pythonCode} onChange={(event) => setPythonCode(event.target.value)} />
            <Space style={{ marginTop: 10 }}>
              <Button type="primary" onClick={runPython}>
                运行 Python 单元
              </Button>
            </Space>

            <Typography.Title level={5} style={{ marginTop: 14 }}>
              输出
            </Typography.Title>
            <Input.TextArea className="code-box" autoSize={{ minRows: 4, maxRows: 8 }} readOnly value={pythonStdout || "(无 stdout 输出)"} />
            <Typography.Title level={5} style={{ marginTop: 10 }}>
              结果预览
            </Typography.Title>
            <Input.TextArea
              className="code-box"
              autoSize={{ minRows: 4, maxRows: 8 }}
              readOnly
              value={pythonResult ? JSON.stringify(pythonResult, null, 2) : "(无 _result 输出)"}
            />
            {pythonError ? (
              <>
                <Typography.Title level={5} style={{ marginTop: 10, color: "#c73d37" }}>
                  错误
                </Typography.Title>
                <Input.TextArea className="code-box" autoSize={{ minRows: 4, maxRows: 8 }} readOnly value={pythonError} />
              </>
            ) : null}
          </Card>
        </Col>
      </Row>

      <Card className="surface-card analysis-result-card" title="查询结果集">
        {queryResult?.rows?.length ? (
          <div className="analysis-result-scroll-shell">
            <Table
              rowKey={(_, index) => `${index}`}
              columns={resultColumns}
              dataSource={queryResult.rows}
              size="small"
              scroll={{ x: "max-content", y: 420 }}
              pagination={{
                current: resultPageCurrent,
                pageSize: resultPageSize,
                position: ["bottomRight"],
                showSizeChanger: true,
                pageSizeOptions: resultPageSizeOptions,
                onShowSizeChange: (_, size) => {
                  setResultPageSize(size);
                  setResultPageCurrent(1);
                },
                onChange: (page, size) => {
                  setResultPageCurrent(page);
                  setResultPageSize(size);
                },
              }}
            />
          </div>
        ) : (
          <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="运行 SQL 后展示结果" />
        )}
      </Card>
    </Space>
  );
}
