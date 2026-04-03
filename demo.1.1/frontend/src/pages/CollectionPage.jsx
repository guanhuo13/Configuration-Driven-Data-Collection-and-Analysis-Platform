import {
  Button,
  Card,
  Col,
  Descriptions,
  Divider,
  Dropdown,
  Empty,
  Form,
  Input,
  InputNumber,
  Modal,
  message,
  Popconfirm,
  Row,
  Select,
  Space,
  Switch,
  Tooltip,
  Tree,
  Tag,
  Typography,
} from "antd";
import { StarFilled } from "@ant-design/icons";
import { useEffect, useMemo, useState } from "react";

import { collectionApi, fileApi, systemApi, workflowApi } from "../api/client";

const parseOptions = [
  { value: "json_path", label: "JSON 结构" },
  { value: "xpath", label: "XPath" },
  { value: "css", label: "CSS Selector" },
];

const modeOptions = [
  { value: "api", label: "API" },
  { value: "static", label: "静态解析" },
  { value: "dynamic", label: "动态自动化" },
];

const canvasModuleMap = {
  call: "调用配置层",
  storage: "存储配置层",
  extract: "提取配置层",
  anti_bot: "反爬策略",
};

const canvasFlowOrder = ["call", "storage", "extract", "anti_bot"];

const defaultAntiBotConfig = {
  proxy_pool: [],
  proxy_mode: "random",
  request_retry_count: 2,
  request_retry_backoff_seconds: 0.8,
  random_delay_min_ms: 200,
  random_delay_max_ms: 1200,
  user_agent_pool: [],
  spoof_headers: {},
};

function normalizeCanvasBlocks(raw) {
  if (!Array.isArray(raw)) {
    return [];
  }

  const validKeys = new Set(Object.keys(canvasModuleMap));
  const deduped = [];
  const seen = new Set();

  for (const item of raw) {
    if (typeof item !== "string") {
      continue;
    }
    const key = item.trim();
    if (!validKeys.has(key) || seen.has(key)) {
      continue;
    }
    seen.add(key);
    deduped.push(key);
  }

  return deduped;
}

function buildCanvasLinks(blocks) {
  const present = new Set(blocks || []);
  const links = [];

  for (let idx = 0; idx < canvasFlowOrder.length - 1; idx += 1) {
    const from = canvasFlowOrder[idx];
    const to = canvasFlowOrder[idx + 1];
    if (present.has(from) && present.has(to)) {
      links.push({ from, to });
    }
  }

  return links;
}

function safeJson(text, fallback) {
  try {
    return JSON.parse(text);
  } catch {
    return fallback;
  }
}

function buildAntiBotPayload(baseConfig, proxyText, uaText, spoofText) {
  return {
    ...baseConfig,
    proxy_pool: (proxyText || "")
      .split("\n")
      .map((item) => item.trim())
      .filter(Boolean),
    user_agent_pool: (uaText || "")
      .split("\n")
      .map((item) => item.trim())
      .filter(Boolean),
    spoof_headers: safeJson(spoofText, {}),
  };
}

function applyAntiBotEditor(payload, applyConfig, applyProxyText, applyUaText, applySpoofText) {
  applyConfig(payload);
  applyProxyText((payload.proxy_pool || []).join("\n"));
  applyUaText((payload.user_agent_pool || []).join("\n"));
  applySpoofText(JSON.stringify(payload.spoof_headers || {}, null, 2));
}

function isAbsolutePath(path) {
  if (!path) return false;
  return /^[a-zA-Z]:[\\/]/.test(path) || path.startsWith("/") || path.startsWith("\\\\");
}

function joinPath(base, target) {
  if (!base) return target || "";
  if (!target) return base;
  const normalizedBase = base.replace(/[\\/]+$/, "");
  const normalizedTarget = target.replace(/^[\\/]+/, "");
  return `${normalizedBase}/${normalizedTarget}`;
}

export default function CollectionPage() {
  const [idBundle, setIdBundle] = useState({
    collection_id: "",
    call_id: "",
    extract_id: "",
    storage_id: "",
  });
  const [callConfig, setCallConfig] = useState({
    input_mode: "url",
    url: "",
    curl_command: "",
    method: "GET",
    headers: {},
    params: {},
    body: null,
    cookies: {},
    timeout_seconds: 20,
    verify_tls: true,
  });
  const [storageConfig, setStorageConfig] = useState({
    storage_name: "collection_output",
    storage_path: "runs/collection",
    csv_file_name: "",
    raw_dump_enabled: true,
  });
  const [extractConfig, setExtractConfig] = useState({
    mode: "api",
    parser: "json_path",
    item_selector: "",
    rules: [{ field: "title", selector: "", json_path: "title", attr: "" }],
  });
  const [antiBot, setAntiBot] = useState(defaultAntiBotConfig);
  const [headersText, setHeadersText] = useState("{}");
  const [paramsText, setParamsText] = useState("{}");
  const [bodyText, setBodyText] = useState("null");
  const [proxyPoolText, setProxyPoolText] = useState("");
  const [uaPoolText, setUaPoolText] = useState("");
  const [spoofHeadersText, setSpoofHeadersText] = useState("{}");
  const [globalAntiBot, setGlobalAntiBot] = useState(defaultAntiBotConfig);
  const [globalProxyPoolText, setGlobalProxyPoolText] = useState("");
  const [globalUaPoolText, setGlobalUaPoolText] = useState("");
  const [globalSpoofHeadersText, setGlobalSpoofHeadersText] = useState("{}");
  const [globalAntiBotOpen, setGlobalAntiBotOpen] = useState(false);
  const [globalAntiBotSaving, setGlobalAntiBotSaving] = useState(false);
  const [runSummary, setRunSummary] = useState(null);
  const [running, setRunning] = useState(false);
  const [canvasBlocks, setCanvasBlocks] = useState([]);
  const [activeCanvasModule, setActiveCanvasModule] = useState(null);

  const [configTree, setConfigTree] = useState([]);
  const [selectedConfigKey, setSelectedConfigKey] = useState("");
  const [workspaceRoot, setWorkspaceRoot] = useState("");
  const antiBotEnabled = canvasBlocks.includes("anti_bot");

  const orderedCanvasBlocks = useMemo(() => {
    const present = new Set(canvasBlocks);
    return canvasFlowOrder.filter((key) => present.has(key));
  }, [canvasBlocks]);

  const canvasLinks = useMemo(() => buildCanvasLinks(canvasBlocks), [canvasBlocks]);

  useEffect(() => {
    loadWorkspaceRoot();
    refreshCollectionIds();
    loadConfigTree();
    loadAntiBot();
  }, []);

  const resolveAbsolutePath = (path) => {
    if (!path) return "";
    if (isAbsolutePath(path)) return path;
    if (!workspaceRoot) return path;
    return joinPath(workspaceRoot, path);
  };

  const loadWorkspaceRoot = async () => {
    try {
      const data = await systemApi.workspaceRoot();
      const root = String(data?.workspace_root || "").trim();
      if (root) {
        setWorkspaceRoot(root);
      }
    } catch {
      // Ignore workspace root failure and keep relative display as fallback.
    }
  };

  const refreshCollectionIds = async () => {
    try {
      const data = await collectionApi.newIds();
      setIdBundle(data);
      setStorageConfig((prev) => ({ ...prev, storage_name: data.storage_id }));
    } catch (error) {
      message.warning(`生成采集ID失败: ${error.message}`);
    }
  };

  const loadConfigTree = async () => {
    try {
      const data = await collectionApi.getConfigTree();
      const nextTree = Array.isArray(data) ? data : [];
      setConfigTree(nextTree);
      setSelectedConfigKey((prev) => (prev && findNodeByKey(nextTree, prev) ? prev : ""));
    } catch (error) {
      message.warning(`读取采集配置树失败: ${error.message}`);
    }
  };

  const loadAntiBot = async () => {
    try {
      const data = await collectionApi.getAntiBot();
      applyAntiBotEditor(data, setAntiBot, setProxyPoolText, setUaPoolText, setSpoofHeadersText);
    } catch (error) {
      message.warning(`读取反爬配置失败: ${error.message}`);
    }
  };

  const loadGlobalAntiBot = async () => {
    try {
      const data = await collectionApi.getAntiBot();
      applyAntiBotEditor(data, setGlobalAntiBot, setGlobalProxyPoolText, setGlobalUaPoolText, setGlobalSpoofHeadersText);
    } catch (error) {
      message.warning(`读取全局策略失败: ${error.message}`);
    }
  };

  const onOpenGlobalAntiBot = async () => {
    setGlobalAntiBotOpen(true);
    await loadGlobalAntiBot();
  };

  const onParseCurl = async () => {
    if (!callConfig.curl_command.trim()) {
      message.warning("请先输入 curl 命令");
      return;
    }
    try {
      const data = await collectionApi.parseCurl(callConfig.curl_command);
      setCallConfig((prev) => ({ ...prev, ...data, input_mode: "curl" }));
      setHeadersText(JSON.stringify(data.headers || {}, null, 2));
      setParamsText(JSON.stringify(data.params || {}, null, 2));
      setBodyText(JSON.stringify(data.body, null, 2));
      message.success("curl 解析成功");
    } catch (error) {
      message.error(`curl 解析失败: ${error.message}`);
    }
  };

  const onSaveAntiBot = async () => {
    const payload = buildAntiBotPayload(antiBot, proxyPoolText, uaPoolText, spoofHeadersText);

    setAntiBot(payload);
    message.success("已应用到当前采集配置（不会修改全局策略）");
  };

  const onSaveGlobalAntiBot = async () => {
    const payload = buildAntiBotPayload(globalAntiBot, globalProxyPoolText, globalUaPoolText, globalSpoofHeadersText);
    try {
      setGlobalAntiBotSaving(true);
      const data = await collectionApi.saveAntiBot(payload);
      applyAntiBotEditor(data, setGlobalAntiBot, setGlobalProxyPoolText, setGlobalUaPoolText, setGlobalSpoofHeadersText);
      message.success("全局策略已保存");
    } catch (error) {
      message.error(`保存全局策略失败: ${error.message}`);
    } finally {
      setGlobalAntiBotSaving(false);
    }
  };

  const nodeConfig = useMemo(() => {
    const localAntiBot = buildAntiBotPayload(antiBot, proxyPoolText, uaPoolText, spoofHeadersText);

    return {
      ids: idBundle,
      call: {
        ...callConfig,
        headers: safeJson(headersText, {}),
        params: safeJson(paramsText, {}),
        body: safeJson(bodyText, null),
      },
      storage: storageConfig,
      extract: extractConfig,
      anti_bot_enabled: antiBotEnabled,
      ...(antiBotEnabled ? { anti_bot: localAntiBot } : {}),
    };
  }, [antiBot, antiBotEnabled, bodyText, callConfig, extractConfig, headersText, idBundle, paramsText, proxyPoolText, spoofHeadersText, storageConfig, uaPoolText]);

  useEffect(() => {
    if (!workspaceRoot) return;
    setStorageConfig((prev) => ({
      ...prev,
      storage_path: resolveAbsolutePath(prev.storage_path),
    }));
  }, [workspaceRoot]);

  function findNodeByKey(nodes, key) {
    for (const node of nodes || []) {
      if (node.key === key) return node;
      const fromChildren = findNodeByKey(node.children || [], key);
      if (fromChildren) return fromChildren;
    }
    return null;
  }

  function getParentFolder(key) {
    const idx = key.lastIndexOf("/");
    if (idx < 0) return "";
    return key.slice(0, idx);
  }

  function resolveTargetFolder() {
    if (!selectedConfigKey) return "";
    const node = findNodeByKey(configTree, selectedConfigKey);
    if (!node) return "";
    if (node.kind === "folder") return node.key;
    return getParentFolder(node.key);
  }

  function removeNodeByKey(nodes, targetKey) {
    return (nodes || []).reduce((acc, node) => {
      if (node.key === targetKey) {
        return acc;
      }
      const children = node.children || [];
      const nextChildren = children.length ? removeNodeByKey(children, targetKey) : children;
      if (nextChildren !== children) {
        acc.push({ ...node, children: nextChildren });
      } else {
        acc.push(node);
      }
      return acc;
    }, []);
  }

  const onCreateFolder = async () => {
    const folderName = window.prompt("请输入新建文件夹名称");
    if (!folderName || !folderName.trim()) {
      return;
    }
    try {
      await collectionApi.createConfigFolder(resolveTargetFolder() || null, folderName.trim());
      message.success("文件夹已创建");
      await loadConfigTree();
    } catch (error) {
      message.error(`创建文件夹失败: ${error.message}`);
    }
  };

  const onRenameFolder = async (folderPath, currentName) => {
    const newName = window.prompt("请输入新的文件夹名称", currentName || "");
    if (!newName || !newName.trim()) {
      return;
    }
    try {
      await collectionApi.renameConfigFolder(folderPath, newName.trim());
      message.success("文件夹已重命名");
      await loadConfigTree();
    } catch (error) {
      message.error(`重命名失败: ${error.message}`);
    }
  };

  const onDeleteFolder = (folderPath) => {
    const affected = selectedConfigKey && (selectedConfigKey === folderPath || selectedConfigKey.startsWith(`${folderPath}/`));
    if (affected) {
      setSelectedConfigKey("");
    }
    setConfigTree((prev) => removeNodeByKey(prev, folderPath));
    message.success(`文件夹已从前端视图删除: ${folderPath}`);
  };

  const onDeleteConfig = async (node) => {
    try {
      const data = await fileApi.deleteFile(node.path);
      if (selectedConfigKey === node.key) {
        setSelectedConfigKey("");
      }
      setConfigTree((prev) => removeNodeByKey(prev, node.key));
      message.success(`配置已删除: ${data?.data?.path || node.path}`);
    } catch (error) {
      message.error(`删除配置失败: ${error.message}`);
    }
  };

  const onOpenSelectedConfigDirectory = async () => {
    if (!selectedConfigKey) {
      message.warning("请先在采集配置树中选择一个节点");
      return;
    }
    const node = findNodeByKey(configTree, selectedConfigKey);
    if (!node?.path) {
      message.warning("当前选中节点缺少可打开路径");
      return;
    }
    try {
      await fileApi.openDirectory(node.path);
      message.success("已打开选中项所在目录");
    } catch (error) {
      message.error(`打开目录失败: ${error.message}`);
    }
  };

  const onOpenStorageDirectory = async () => {
    const targetPath = (absoluteStoragePath || "").trim();
    if (!targetPath) {
      message.warning("请先填写存储路径");
      return;
    }
    try {
      await fileApi.openDirectory(targetPath);
      message.success("已打开存储目录");
    } catch (error) {
      message.error(`打开存储目录失败: ${error.message}`);
    }
  };

  const renderTreeTitle = (node) => {
    const items =
      node.kind === "folder"
        ? [
            { key: "rename", label: "重命名" },
            { key: "delete", label: "删除", danger: true },
          ]
        : [
            {
              key: "delete",
              danger: true,
              label: (
                <Popconfirm
                  title="确认删除该配置吗？"
                  description="删除后不可恢复。"
                  okText="删除"
                  cancelText="取消"
                  onConfirm={() => onDeleteConfig(node)}
                >
                  <span style={{ color: "#ff4d4f" }} onClick={(event) => event.stopPropagation()}>
                    删除配置
                  </span>
                </Popconfirm>
              ),
            },
          ];

    return (
      <Dropdown
        trigger={["contextMenu"]}
        menu={{
          items,
          onClick: ({ key }) => {
            if (node.kind === "folder" && key === "rename") {
              onRenameFolder(node.key, node.title);
            } else if (node.kind === "folder" && key === "delete") {
              onDeleteFolder(node.key);
            }
          },
        }}
      >
        <div style={{ display: "block", width: "100%" }}>{node.title}</div>
      </Dropdown>
    );
  };

  const onSaveConfigTree = async () => {
    if (!idBundle.collection_id) {
      message.warning("collection_id 为空，请先刷新ID");
      return;
    }
    try {
      const folderPath = resolveTargetFolder() || null;
      const payload = {
        ...nodeConfig,
        canvas_blocks: canvasBlocks,
        canvas_links: canvasLinks,
        saved_at: new Date().toISOString(),
      };
      const data = await collectionApi.saveConfig(folderPath, idBundle.collection_id, payload);
      message.success(`配置已保存: ${data.config_path}`);
      await loadConfigTree();
    } catch (error) {
      message.error(`保存配置失败: ${error.message}`);
    }
  };

  const applyLoadedConfig = (config) => {
    if (!config || typeof config !== "object") {
      message.error("配置内容格式错误");
      return;
    }
    if (config.ids) {
      setIdBundle((prev) => ({ ...prev, ...config.ids }));
    }
    if (config.call) {
      const nextCall = { ...callConfig, ...config.call };
      setCallConfig(nextCall);
      setHeadersText(JSON.stringify(nextCall.headers || {}, null, 2));
      setParamsText(JSON.stringify(nextCall.params || {}, null, 2));
      setBodyText(JSON.stringify(nextCall.body, null, 2));
    }
    if (config.storage) {
      const nextStorage = { ...config.storage };
      if (typeof nextStorage.storage_path === "string") {
        nextStorage.storage_path = resolveAbsolutePath(nextStorage.storage_path);
      }
      setStorageConfig((prev) => ({ ...prev, ...nextStorage }));
    }
    if (config.extract) {
      setExtractConfig((prev) => ({ ...prev, ...config.extract }));
    }
    if (config.anti_bot) {
      const nextAntiBot = { ...antiBot, ...config.anti_bot };
      applyAntiBotEditor(nextAntiBot, setAntiBot, setProxyPoolText, setUaPoolText, setSpoofHeadersText);
    }

    const loadedCanvasBlocks = normalizeCanvasBlocks(
      Array.isArray(config.canvas_blocks) ? config.canvas_blocks : config.workspace?.canvas_blocks
    );
    const inferredAntiBotEnabled =
      loadedCanvasBlocks.includes("anti_bot") ||
      Boolean(config.anti_bot_enabled) ||
      (config.anti_bot && typeof config.anti_bot === "object");

    if (inferredAntiBotEnabled && !loadedCanvasBlocks.includes("anti_bot")) {
      loadedCanvasBlocks.push("anti_bot");
    }

    setCanvasBlocks(loadedCanvasBlocks);
    setActiveCanvasModule((prev) => (loadedCanvasBlocks.includes(prev) ? prev : null));
  };

  const onSelectTree = async (keys, info) => {
    const key = (keys && keys[0]) || "";
    setSelectedConfigKey(key);
    if (!key || info?.node?.kind !== "config") {
      return;
    }
    try {
      const data = await collectionApi.loadConfig(key);
      applyLoadedConfig(data.config);
      message.success(`已加载配置: ${key}`);
    } catch (error) {
      message.error(`加载配置失败: ${error.message}`);
    }
  };

  const waitRunCompleted = async (runId) => {
    const terminalStates = ["success", "failed", "cancelled"];
    for (let i = 0; i < 30; i += 1) {
      const run = await workflowApi.getRun(runId);
      if (terminalStates.includes(run.status)) {
        return run;
      }
      await new Promise((resolve) => {
        setTimeout(resolve, 1000);
      });
    }
    return await workflowApi.getRun(runId);
  };

  const onRunCollection = async () => {
    if (callConfig.input_mode === "url" && !callConfig.url.trim()) {
      message.warning("请输入 URL 后再执行采集");
      return;
    }
    if (callConfig.input_mode === "curl" && !callConfig.curl_command.trim()) {
      message.warning("请输入 curl 命令后再执行采集");
      return;
    }

    const workflow = {
      workflow_id: `wf_collection_${Date.now()}`,
      name: `采集节点执行_${idBundle.collection_id || "adhoc"}`,
      execution: {
        max_concurrency: 1,
        failure_policy: "fail_fast",
      },
      nodes: [
        {
          node_id: `col_run_${Date.now()}`,
          node_type: "collection",
          name: "采集节点运行",
          depends_on: [],
          input_bindings: [],
          output_bindings: [{ output_key: "collection_output", artifact_type: "csv" }],
          parameters: {
            ...nodeConfig,
          },
        },
      ],
    };

    try {
      setRunning(true);
      const submit = await workflowApi.execute(workflow);
      if (!submit.accepted || !submit.run_id) {
        message.error(submit.message || "运行请求未被接收");
        return;
      }
      message.success(`运行已提交: ${submit.run_id}`);
      const runDetail = await waitRunCompleted(submit.run_id);
      setRunSummary(runDetail);
      message.success(`采集执行完成，状态: ${runDetail.status}`);
    } catch (error) {
      message.error(`采集执行失败: ${error.message}`);
    } finally {
      setRunning(false);
    }
  };

  const onCreateCanvasBlock = (key) => {
    setCanvasBlocks((prev) => {
      if (prev.includes(key)) {
        message.info(`${canvasModuleMap[key]} 已存在`);
        return prev;
      }
      return [...prev, key];
    });
  };

  const renderCallEditor = () => (
    <Form layout="vertical">
      <Form.Item label="输入模式">
        <Select
          value={callConfig.input_mode}
          onChange={(value) => setCallConfig((prev) => ({ ...prev, input_mode: value }))}
          options={[
            { value: "url", label: "URL" },
            { value: "curl", label: "curl 命令" },
          ]}
        />
      </Form.Item>

      {callConfig.input_mode === "curl" ? (
        <>
          <Form.Item label="curl 命令">
            <Input.TextArea
              autoSize={{ minRows: 4 }}
              value={callConfig.curl_command}
              onChange={(event) => setCallConfig((prev) => ({ ...prev, curl_command: event.target.value }))}
            />
          </Form.Item>

          <Row gutter={10}>
            <Col span={12}>
              <Form.Item label="Method">
                <Select
                  value={callConfig.method}
                  onChange={(value) => setCallConfig((prev) => ({ ...prev, method: value }))}
                  options={["GET", "POST", "PUT", "DELETE"].map((item) => ({ value: item, label: item }))}
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="超时(秒)">
                <InputNumber
                  min={1}
                  max={300}
                  value={callConfig.timeout_seconds}
                  style={{ width: "100%" }}
                  onChange={(value) => setCallConfig((prev) => ({ ...prev, timeout_seconds: value || 20 }))}
                />
              </Form.Item>
            </Col>
          </Row>

          <Form.Item label="Headers(JSON)">
            <Input.TextArea className="code-box" value={headersText} onChange={(event) => setHeadersText(event.target.value)} />
          </Form.Item>
          <Form.Item label="Params(JSON)">
            <Input.TextArea className="code-box" value={paramsText} onChange={(event) => setParamsText(event.target.value)} />
          </Form.Item>
          <Form.Item label="Body(JSON)">
            <Input.TextArea className="code-box" value={bodyText} onChange={(event) => setBodyText(event.target.value)} />
          </Form.Item>
          <Button onClick={onParseCurl}>解析 curl</Button>
        </>
      ) : (
        <div style={{ padding: 12, border: "1px solid #c8f0ea", borderRadius: 10, background: "rgba(217,255,245,0.25)" }}>
          <Typography.Text style={{ display: "block", marginBottom: 8, color: "#0a5d57" }}>URL 直连模式（无需解析）</Typography.Text>
          <Form.Item label="URL" style={{ marginBottom: 0 }}>
            <Input
              value={callConfig.url}
              onChange={(event) => setCallConfig((prev) => ({ ...prev, url: event.target.value }))}
              placeholder="https://example.com/api/news"
            />
          </Form.Item>
          <Row gutter={10} style={{ marginTop: 10 }}>
            <Col span={12}>
              <Form.Item label="Method" style={{ marginBottom: 0 }}>
                <Select
                  value={callConfig.method}
                  onChange={(value) => setCallConfig((prev) => ({ ...prev, method: value }))}
                  options={["GET", "POST", "PUT", "DELETE"].map((item) => ({ value: item, label: item }))}
                />
              </Form.Item>
            </Col>
            <Col span={12}>
              <Form.Item label="超时(秒)" style={{ marginBottom: 0 }}>
                <InputNumber
                  min={1}
                  max={300}
                  value={callConfig.timeout_seconds}
                  style={{ width: "100%" }}
                  onChange={(value) => setCallConfig((prev) => ({ ...prev, timeout_seconds: value || 20 }))}
                />
              </Form.Item>
            </Col>
          </Row>
        </div>
      )}
    </Form>
  );

  const renderStorageEditor = () => (
    <Form layout="vertical">
      <Form.Item label="存储名(storage_name)">
        <Input
          value={storageConfig.storage_name}
          onChange={(event) => setStorageConfig((prev) => ({ ...prev, storage_name: event.target.value }))}
        />
      </Form.Item>
      <Form.Item label="存储路径(storage_path, 绝对路径)">
        <Space.Compact style={{ width: "100%" }}>
          <Input
            value={absoluteStoragePath}
            onChange={(event) =>
              setStorageConfig((prev) => ({
                ...prev,
                storage_path: resolveAbsolutePath(event.target.value),
              }))
            }
          />
          <Button onClick={onOpenStorageDirectory}>打开目录</Button>
        </Space.Compact>
      </Form.Item>
      <Form.Item label="CSV 文件名(csv_file_name)">
        <Input
          value={storageConfig.csv_file_name}
          onChange={(event) => setStorageConfig((prev) => ({ ...prev, csv_file_name: event.target.value }))}
          placeholder="留空则自动命名"
        />
      </Form.Item>
      <Form.Item label="保存原始响应(raw dump)">
        <Switch
          checked={storageConfig.raw_dump_enabled}
          onChange={(checked) => setStorageConfig((prev) => ({ ...prev, raw_dump_enabled: checked }))}
        />
      </Form.Item>
      <Tag color="gold">storage_name = {storageConfig.storage_name || "(未设置)"}</Tag>
    </Form>
  );

  const renderExtractEditor = () => (
    <Form layout="vertical">
      <Row gutter={10}>
        <Col span={12}>
          <Form.Item label="模式">
            <Select
              value={extractConfig.mode}
              options={modeOptions}
              onChange={(value) => setExtractConfig((prev) => ({ ...prev, mode: value }))}
            />
          </Form.Item>
        </Col>
        <Col span={12}>
          <Form.Item label="解析方法">
            <Select
              value={extractConfig.parser}
              options={parseOptions}
              onChange={(value) => setExtractConfig((prev) => ({ ...prev, parser: value }))}
            />
          </Form.Item>
        </Col>
      </Row>

      <Form.Item label="item_selector">
        <Input
          value={extractConfig.item_selector}
          onChange={(event) => setExtractConfig((prev) => ({ ...prev, item_selector: event.target.value }))}
          placeholder="如 items/list/news"
        />
      </Form.Item>

      <Divider orientation="left">提取规则</Divider>
      {extractConfig.rules.map((rule, idx) => (
        <Card key={`rule-${idx}`} size="small" style={{ marginBottom: 10 }}>
          <Row gutter={8}>
            <Col span={6}>
              <Input
                placeholder="field"
                value={rule.field}
                onChange={(event) => {
                  const next = [...extractConfig.rules];
                  next[idx].field = event.target.value;
                  setExtractConfig((prev) => ({ ...prev, rules: next }));
                }}
              />
            </Col>
            <Col span={8}>
              <Input
                placeholder="selector"
                value={rule.selector}
                onChange={(event) => {
                  const next = [...extractConfig.rules];
                  next[idx].selector = event.target.value;
                  setExtractConfig((prev) => ({ ...prev, rules: next }));
                }}
              />
            </Col>
            <Col span={8}>
              <Input
                placeholder="json_path"
                value={rule.json_path}
                onChange={(event) => {
                  const next = [...extractConfig.rules];
                  next[idx].json_path = event.target.value;
                  setExtractConfig((prev) => ({ ...prev, rules: next }));
                }}
              />
            </Col>
            <Col span={2}>
              <Button
                danger
                onClick={() => {
                  const next = extractConfig.rules.filter((_, itemIdx) => itemIdx !== idx);
                  setExtractConfig((prev) => ({ ...prev, rules: next }));
                }}
              >
                删
              </Button>
            </Col>
          </Row>
        </Card>
      ))}

      <Button
        type="dashed"
        onClick={() =>
          setExtractConfig((prev) => ({
            ...prev,
            rules: [...prev.rules, { field: "", selector: "", json_path: "", attr: "" }],
          }))
        }
      >
        新增规则
      </Button>
    </Form>
  );

  const renderAntiBotEditor = () => (
    <Form layout="vertical">
      <Row gutter={10}>
        <Col span={12}>
          <Form.Item label="重试次数">
            <InputNumber
              min={0}
              max={10}
              value={antiBot.request_retry_count}
              style={{ width: "100%" }}
              onChange={(value) => setAntiBot((prev) => ({ ...prev, request_retry_count: value || 0 }))}
            />
          </Form.Item>
        </Col>
        <Col span={12}>
          <Form.Item label="退避秒数">
            <InputNumber
              min={0}
              max={60}
              step={0.1}
              value={antiBot.request_retry_backoff_seconds}
              style={{ width: "100%" }}
              onChange={(value) =>
                setAntiBot((prev) => ({ ...prev, request_retry_backoff_seconds: value || 0 }))
              }
            />
          </Form.Item>
        </Col>
      </Row>

      <Row gutter={10}>
        <Col span={12}>
          <Form.Item label="随机延迟最小(ms)">
            <InputNumber
              min={0}
              max={60000}
              value={antiBot.random_delay_min_ms}
              style={{ width: "100%" }}
              onChange={(value) => setAntiBot((prev) => ({ ...prev, random_delay_min_ms: value || 0 }))}
            />
          </Form.Item>
        </Col>
        <Col span={12}>
          <Form.Item label="随机延迟最大(ms)">
            <InputNumber
              min={0}
              max={60000}
              value={antiBot.random_delay_max_ms}
              style={{ width: "100%" }}
              onChange={(value) => setAntiBot((prev) => ({ ...prev, random_delay_max_ms: value || 0 }))}
            />
          </Form.Item>
        </Col>
      </Row>

      <Form.Item label="代理池(proxy_pool) 每行一个">
        <Input.TextArea autoSize={{ minRows: 3 }} value={proxyPoolText} onChange={(event) => setProxyPoolText(event.target.value)} />
      </Form.Item>
      <Form.Item label="UA池(user_agent_pool) 每行一个">
        <Input.TextArea autoSize={{ minRows: 3 }} value={uaPoolText} onChange={(event) => setUaPoolText(event.target.value)} />
      </Form.Item>
      <Form.Item label="伪装请求头(spoof_headers JSON)">
        <Input.TextArea className="code-box" value={spoofHeadersText} onChange={(event) => setSpoofHeadersText(event.target.value)} />
      </Form.Item>

      <Space>
        <Button onClick={loadAntiBot}>读取全局策略</Button>
        <Button type="primary" onClick={onSaveAntiBot}>
          应用到当前采集配置
        </Button>
      </Space>
    </Form>
  );

  const renderGlobalAntiBotEditor = () => (
    <Form layout="vertical">
      <Row gutter={10}>
        <Col span={12}>
          <Form.Item label="重试次数">
            <InputNumber
              min={0}
              max={10}
              value={globalAntiBot.request_retry_count}
              style={{ width: "100%" }}
              onChange={(value) => setGlobalAntiBot((prev) => ({ ...prev, request_retry_count: value || 0 }))}
            />
          </Form.Item>
        </Col>
        <Col span={12}>
          <Form.Item label="退避秒数">
            <InputNumber
              min={0}
              max={60}
              step={0.1}
              value={globalAntiBot.request_retry_backoff_seconds}
              style={{ width: "100%" }}
              onChange={(value) =>
                setGlobalAntiBot((prev) => ({ ...prev, request_retry_backoff_seconds: value || 0 }))
              }
            />
          </Form.Item>
        </Col>
      </Row>

      <Row gutter={10}>
        <Col span={12}>
          <Form.Item label="随机延迟最小(ms)">
            <InputNumber
              min={0}
              max={60000}
              value={globalAntiBot.random_delay_min_ms}
              style={{ width: "100%" }}
              onChange={(value) => setGlobalAntiBot((prev) => ({ ...prev, random_delay_min_ms: value || 0 }))}
            />
          </Form.Item>
        </Col>
        <Col span={12}>
          <Form.Item label="随机延迟最大(ms)">
            <InputNumber
              min={0}
              max={60000}
              value={globalAntiBot.random_delay_max_ms}
              style={{ width: "100%" }}
              onChange={(value) => setGlobalAntiBot((prev) => ({ ...prev, random_delay_max_ms: value || 0 }))}
            />
          </Form.Item>
        </Col>
      </Row>

      <Form.Item label="代理池(proxy_pool) 每行一个">
        <Input.TextArea
          autoSize={{ minRows: 3 }}
          value={globalProxyPoolText}
          onChange={(event) => setGlobalProxyPoolText(event.target.value)}
        />
      </Form.Item>
      <Form.Item label="UA池(user_agent_pool) 每行一个">
        <Input.TextArea
          autoSize={{ minRows: 3 }}
          value={globalUaPoolText}
          onChange={(event) => setGlobalUaPoolText(event.target.value)}
        />
      </Form.Item>
      <Form.Item label="伪装请求头(spoof_headers JSON)">
        <Input.TextArea
          className="code-box"
          value={globalSpoofHeadersText}
          onChange={(event) => setGlobalSpoofHeadersText(event.target.value)}
        />
      </Form.Item>

      <Space>
        <Button onClick={loadGlobalAntiBot}>读取后端全局策略</Button>
        <Button type="primary" loading={globalAntiBotSaving} onClick={onSaveGlobalAntiBot}>
          保存全局策略
        </Button>
      </Space>
    </Form>
  );

  const absoluteStoragePath = useMemo(() => resolveAbsolutePath(storageConfig.storage_path), [storageConfig.storage_path, workspaceRoot]);

  return (
    <Space direction="vertical" size={16} style={{ width: "100%" }} className="fade-stagger">
      <div className="hero-panel">
        <Typography.Title level={3} style={{ color: "#ebfffd", marginTop: 0 }}>
          采集节点三层解耦配置器
        </Typography.Title>
        <Typography.Paragraph style={{ color: "#cdeae6", marginBottom: 0 }}>
          调用、存储、提取分层配置，支持 curl 解析与反爬策略集中管理。
        </Typography.Paragraph>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={8}>
          <Card
            className="surface-card"
            title={
              <Space size={6} align="center">
                <Tooltip
                  color="#000"
                  title={<span style={{ color: "#fff" }}>文件夹只能进入配置目录手动删除</span>}
                >
                  <StarFilled style={{ fontSize: 14, lineHeight: 1, color: "#111", cursor: "help" }} />
                </Tooltip>
                <span>采集配置树</span>
              </Space>
            }
            extra={
              <Space>
                <Button size="small" onClick={onCreateFolder}>
                  新建文件夹
                </Button>
                <Button size="small" onClick={onOpenSelectedConfigDirectory}>
                  打开选中文件目录
                </Button>
                <Button size="small" type="primary" onClick={onSaveConfigTree}>
                  保存当前配置
                </Button>
              </Space>
            }
          >
            {configTree.length ? (
              <Tree
                blockNode
                treeData={configTree}
                selectedKeys={selectedConfigKey ? [selectedConfigKey] : []}
                onSelect={onSelectTree}
                titleRender={renderTreeTitle}
              />
            ) : (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="暂无配置，可先保存一次" />
            )}
          </Card>
        </Col>
        <Col xs={24} lg={16}>
          <Card className="surface-card" title="采集ID与执行">
            <Descriptions size="small" column={2} bordered>
              <Descriptions.Item label="采集ID(collection_id)">{idBundle.collection_id || "-"}</Descriptions.Item>
              <Descriptions.Item label="调用ID(call_id)">{idBundle.call_id || "-"}</Descriptions.Item>
              <Descriptions.Item label="提取ID(extract_id)">{idBundle.extract_id || "-"}</Descriptions.Item>
              <Descriptions.Item label="存储ID(storage_id)">{idBundle.storage_id || "-"}</Descriptions.Item>
            </Descriptions>
            <Space style={{ marginTop: 12 }} wrap>
              <Button onClick={refreshCollectionIds}>刷新一组ID</Button>
              <Button type="primary" loading={running} onClick={onRunCollection}>
                运行采集节点
              </Button>
              <Button onClick={loadConfigTree}>刷新配置树</Button>
            </Space>

            {runSummary ? (
              <Descriptions size="small" style={{ marginTop: 12 }} bordered column={2}>
                <Descriptions.Item label="run_id">{runSummary.run_id}</Descriptions.Item>
                <Descriptions.Item label="status">{runSummary.status}</Descriptions.Item>
                <Descriptions.Item label="workflow_id">{runSummary.workflow_id}</Descriptions.Item>
                <Descriptions.Item label="workflow_name">{runSummary.workflow_name}</Descriptions.Item>
              </Descriptions>
            ) : null}
          </Card>
        </Col>
      </Row>

      <Card
        className="surface-card"
        title="工作画布（右键创建配置方块，左键打开编辑）"
        extra={<Button onClick={onOpenGlobalAntiBot}>编辑全局策略</Button>}
      >
        <Dropdown
          trigger={["contextMenu"]}
          menu={{
            items: Object.entries(canvasModuleMap).map(([key, label]) => ({ key, label: `创建${label}` })),
            onClick: ({ key }) => onCreateCanvasBlock(key),
          }}
        >
          <div
            style={{
              minHeight: 180,
              border: "1px dashed #9bd7d0",
              borderRadius: 12,
              padding: 12,
              background: "rgba(210, 248, 242, 0.25)",
            }}
          >
            {canvasBlocks.length === 0 ? (
              <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="右键画布可创建 调用/存储/提取/反爬 配置方块" />
            ) : (
              <div style={{ display: "flex", flexWrap: "wrap", alignItems: "center", gap: 8 }}>
                {orderedCanvasBlocks.map((blockKey, idx) => (
                  <div key={blockKey} style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                    {idx > 0 &&
                    canvasFlowOrder.indexOf(orderedCanvasBlocks[idx - 1]) + 1 === canvasFlowOrder.indexOf(blockKey) ? (
                      <Typography.Text style={{ color: "#0f766e", fontWeight: 600 }}>→</Typography.Text>
                    ) : null}
                    <Button type="default" onClick={() => setActiveCanvasModule(blockKey)}>
                      {canvasModuleMap[blockKey]}
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </Dropdown>
      </Card>

      <Modal
        title="调用配置层"
        open={activeCanvasModule === "call"}
        onCancel={() => setActiveCanvasModule(null)}
        footer={null}
        width={920}
        destroyOnHidden={false}
      >
        <Tag color="cyan" style={{ marginBottom: 10 }}>
          call_id: {idBundle.call_id || "-"}
        </Tag>
        {renderCallEditor()}
      </Modal>

      <Modal
        title="存储配置层"
        open={activeCanvasModule === "storage"}
        onCancel={() => setActiveCanvasModule(null)}
        footer={null}
        width={920}
        destroyOnHidden={false}
      >
        <Tag color="processing" style={{ marginBottom: 10 }}>
          storage_id: {idBundle.storage_id || "-"}
        </Tag>
        {renderStorageEditor()}
      </Modal>

      <Modal
        title="提取配置层"
        open={activeCanvasModule === "extract"}
        onCancel={() => setActiveCanvasModule(null)}
        footer={null}
        width={960}
        destroyOnHidden={false}
      >
        <Tag color="geekblue" style={{ marginBottom: 10 }}>
          extract_id: {idBundle.extract_id || "-"}
        </Tag>
        {renderExtractEditor()}
      </Modal>

      <Modal
        title="反爬策略"
        open={activeCanvasModule === "anti_bot"}
        onCancel={() => setActiveCanvasModule(null)}
        footer={null}
        width={920}
        destroyOnHidden={false}
      >
        {renderAntiBotEditor()}
      </Modal>

      <Modal
        title="编辑全局策略"
        open={globalAntiBotOpen}
        onCancel={() => setGlobalAntiBotOpen(false)}
        footer={null}
        width={920}
        destroyOnHidden={false}
      >
        {renderGlobalAntiBotEditor()}
      </Modal>

      <Card className="surface-card" title="采集节点参数预览（可直接放入 workflow.parameters）">
        <Input.TextArea className="code-box" readOnly autoSize={{ minRows: 10, maxRows: 20 }} value={JSON.stringify(nodeConfig, null, 2)} />
      </Card>
    </Space>
  );
}
